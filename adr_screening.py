"""Reproducible record selection: Action Design Research (ADR) in Information Systems.

HOW TO RUN
  1. Put the unchanged exports into a folder called "input" next to this script
     (Web of Science: .txt plain text, Scopus: .csv).
  2. Run:  python adr_screening.py
  3. Results appear in the folder "output". Same input + same rules = same result.
Needs Python 3.8 or newer. No extra packages.
"""
import csv, hashlib, re, unicodedata
from pathlib import Path

# ---------------------------------------------------------------- RULES
# Change rules only here, and note every change in the research diary.

# E3: records without English among their languages are removed
LANGUAGE = "English"

# E4: records with one of these document types are removed
EXCLUDED_TYPES = ["Conference review", "Correction", "Erratum", "Editorial", "Note", "Book"]
# "Book" means whole books. Book chapters stay in.

# E2: title, abstract or author keywords must name ADR,
#     or mention BOTH action research AND design science
ADR_TERMS = r"action[- ]design|\bADR\b"
ACTION_RESEARCH = r"action[- ]research"
DESIGN_SCIENCE = r"design[- ]science|\bDSR\b"

# IS hint (no automatic removal): "yes" = published in an IS outlet, OR at least one IT term
# in title, abstract or author keywords. "check" = neither found. You decide on E1 by reading.
IS_CATEGORIES = ["Computer Science, Information Systems", "Information Science & Library Science"]
IS_OUTLETS = (r"information systems?|mis quarterly|information (technology|management)|"
              r"informatics|desrist|\b(icis|ecis|amcis|pacis|acis)\b|system sciences|wirtschaftsinformatik")
IT_TERMS = (r"information systems?|information technolog|\bICTs?\b|\bIT\b|digital|software|"
            r"platforms?\b|\bapps?\b|\bIoT\b|internet|\bAI\b|artificial intelligence|machine learning|"
            r"chatbots?|algorithm|big data|data (analytics|governance|management|quality|science|warehouse)|"
            r"data-driven|business intelligence|dashboards?|blockchain|cloud|\bERP\b|"
            r"enterprise (systems?|architecture)|cyber|decision support|e-?(government|learning|commerce|health)|"
            r"computer|virtual reality|augmented reality|robot|business process management|process mining|"
            r"\bBIM\b|industry 4\.0|smart (city|cities|service|system)|social media|gamif")
# ---------------------------------------------------------------- END OF RULES

HERE = Path(__file__).resolve().parent

def norm(text):
    text = re.sub(r"<[^>]+>|\[[^\]]*\]", "", text)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def read_wos(path):
    record, tag = {}, None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("ER"):
            g = lambda t: " ".join(record.get(t, []))
            yield dict(file=path.name, database="WoS", id=g("UT"), title=g("TI"), year=g("PY"), source=g("SO"),
                       abstract=g("AB"), keywords=g("DE"), type=g("DT"), language=g("LA"), categories=g("WC"),
                       doi=g("DI"), authors="; ".join(record.get("AU", [])))
            record, tag = {}, None
        elif line[:2].strip() and line[:2] not in ("FN", "VR", "EF"):
            tag = line[:2]
            record.setdefault(tag, []).append(line[3:])
        elif line.startswith("  ") and tag:
            record[tag].append(line[3:])

def read_scopus(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            yield dict(file=path.name, database="Scopus", id=r["EID"], title=r["Title"], year=r["Year"],
                       source=r["Source title"], abstract=r["Abstract"], keywords=r["Author Keywords"],
                       type=r["Document Type"], language=r["Language of Original Document"], categories="",
                       doi=r["DOI"], authors=r["Authors"])

def clean_doi(doi):
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip().lower())

def first_author(r):
    words = norm(re.split("[,;]", r["authors"])[0]).split()
    return words[0] if words else ""

def outlet_class(r):
    return "journal" if r["type"].startswith(("Article", "Review")) else "other"

def deduplicate(records):
    """D1 same record ID, D2 same DOI, D3 same title + first author + outlet class, years at most 1 apart.
    The first record is kept. WoS files are read before Scopus. A journal article and a conference
    paper with the same title are therefore both kept."""
    kept, removed, ids, dois, titles = [], [], {}, {}, {}
    for r in records:
        doi, key = clean_doi(r["doi"]), (norm(r["title"]), first_author(r), outlet_class(r))
        rule = match = None
        if r["id"] in ids: rule, match = "D1 same ID", ids[r["id"]]
        elif doi and doi in dois: rule, match = "D2 same DOI", dois[doi]
        elif key[1]:
            for k in titles.get(key, []):
                if abs(int(k["year"]) - int(r["year"])) <= 1:
                    rule, match = "D3 same title, author, outlet class", k
                    break
        if match is None:
            match = r
            r["merged"] = [r]
            kept.append(r)
        else:
            removed.append(dict(r, rule=rule, kept_id=match["id"]))
            match["merged"].append(r)
        ids[r["id"]] = match
        if doi: dois.setdefault(doi, match)
        titles.setdefault(key, []).append(match)
    return kept, removed

def has(pattern, text):
    return re.search(pattern, text, re.I) is not None

def has_term(pattern, text):
    """IT and AI are matched in capitals only, so the word "it" does not count."""
    strict = [t for t in (r"\bIT\b", r"\bAI\b")]
    loose = "|".join(p for p in pattern.split("|") if p not in strict)
    return has(loose, text) or any(p in pattern and re.search(p, text) for p in strict)

def classify(r):
    m = r["merged"]
    text = " ".join(x[f] for x in m for f in ("title", "abstract", "keywords"))
    if not any(LANGUAGE in x["language"] for x in m): return "Exclude", "E3 not in English"
    types = [t.strip() for t in r["type"].split(";")]
    if any(t == e or (e == "Editorial" and t.startswith(e)) for t in types for e in EXCLUDED_TYPES):
        return "Exclude", "E4 document type"
    if not (has(ADR_TERMS, text) or (has(ACTION_RESEARCH, text) and has(DESIGN_SCIENCE, text))):
        return "Exclude", "E2 ADR not named"
    if not (any(c in x["categories"] for c in IS_CATEGORIES for x in m)
            or any(has(IS_OUTLETS, x["source"]) for x in m) or has_term(IT_TERMS, text)):
        return "Screen by hand", "IS hint: check"
    return "Screen by hand", "IS hint: yes"

def write(path, header, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(header)
        w.writerows(rows)

def main():
    inp, out = HERE / "input", HERE / "output"
    out.mkdir(exist_ok=True)
    files = sorted(inp.glob("*.txt"), key=lambda p: p.name.lower()) + sorted(inp.glob("*.csv"), key=lambda p: p.name.lower())
    if not files: raise SystemExit("No export files found in the folder 'input'.")
    records, counts = [], []
    for p in files:
        part = list(read_wos(p) if p.suffix == ".txt" else read_scopus(p))
        records += part
        counts.append((f"Identified: {p.name}", len(part), "SHA-256 " + hashlib.sha256(p.read_bytes()).hexdigest()))
    kept, removed = deduplicate(records)
    for r in kept: r["decision"], r["reason"] = classify(r)
    n = lambda reason: sum(r["reason"].startswith(reason) for r in kept)
    included = sum(r["decision"] == "Screen by hand" for r in kept)
    rows = counts + [("Records identified", len(records), ""), ("Duplicates removed", len(removed), "Rules D1-D3"),
                     ("Removed: not in English (E3)", n("E3"), ""), ("Removed: document type (E4)", n("E4"), ""),
                     ("Records checked for ADR terms", len(kept) - n("E3") - n("E4"), ""),
                     ("Removed: ADR not named (E2)", n("E2"), ""), 
                     ("Left for manual screening", included, "You decide on IS focus (E1)"),
                     ("   of these, IS hint: yes", n("IS hint: yes"), ""),
                     ("   of these, IS hint: check", n("IS hint: check"), "")]
    write(out / "prisma_counts.csv", ["Step", "n", "Note"], rows)
    write(out / "duplicates.csv", ["Removed ID", "File", "Title", "Year", "DOI", "Rule", "Kept ID"],
          [[r["id"], r["file"], r["title"], r["year"], r["doi"], r["rule"], r["kept_id"]] for r in removed])
    order = sorted(kept, key=lambda r: (r["decision"] != "Screen by hand", r["reason"], norm(r["title"]), r["id"]))
    write(out / "screening.csv",
          ["ID", "Title", "Year", "Source", "Abstract", "Rule decision", "Rule reason", "Manual decision", "Manual reason",
           "Files", "Document type", "DOI", "All IDs"],
          [[r["id"], r["title"], r["year"], r["source"], r["abstract"], r["decision"], r["reason"], "", "",
            " | ".join(sorted({x["file"] for x in r["merged"]})), r["type"], r["doi"],
            " | ".join(dict.fromkeys(x["id"] for x in r["merged"]))] for r in order])
    for step, count, _ in rows: print(f"{count:>6}  {step}")

if __name__ == "__main__":
    main()
