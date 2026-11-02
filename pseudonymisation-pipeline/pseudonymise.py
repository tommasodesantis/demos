"""Consistent pseudonymisation of a small mixed corpus, with a reconciliation report.

Each real person gets one fake identity across every file and format (.eml, .csv, .json, .txt, .pdf).
Files are rebuilt in their own format. A report shows counts in and out, entities treated, a residual
check for leaked originals, and capitalised names the pipeline did not recognise (review list).
Synthetic data only. Run: python pseudonymise.py   (needs PyMuPDF for the PDF)
"""
import csv, hashlib, hmac, io, json, re
from pathlib import Path

import fitz  # PyMuPDF

HERE = Path(__file__).parent
SECRET = b"demo-secret-rotate-per-engagement"
FIRST = ["Mara", "Jonas", "Lena", "Tomas", "Ines", "Pavel", "Nora", "Elias", "Greta", "Viktor", "Sofia", "Luca"]
LAST = ["Ortner", "Brandt", "Vogel", "Haas", "Lindqvist", "Moreau", "Kessler", "Novak", "Almeida", "Reiter", "Falk", "Rossi"]
ORGS = {"Alpenwerk GmbH": "Talbrook Systems", "Northfield Logistics": "Rivermark Freight"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+\d[\d ]{8,14}\d")


def key(name):  # "Keller, Anna" and "Anna Keller" are the same person
    parts = [p.strip() for p in name.split(",")][::-1] if "," in name else name.split()
    return " ".join(parts).lower()


class Directory:
    """Maps each real identity to one fake one, deterministically, and never gives two people the same fake."""

    def __init__(self):
        self.people, self.used, self.counts, self.titles = {}, set(), {}, set()

    def add(self, name, email=None, phone=None):
        k = key(name)
        if k not in self.people:
            n = 0
            while True:
                h = hmac.new(SECRET, f"{k}|{n}".encode(), hashlib.sha256).digest()
                fake = (FIRST[h[0] % len(FIRST)], LAST[h[1] % len(LAST)])
                if fake not in self.used:
                    break
                n += 1
            self.used.add(fake)
            first, last = name.split(",")[::-1] if "," in name else name.split(" ", 1)
            self.people[k] = dict(real=(first.strip(), last.strip()), fake=fake, emails=set(), phones=set(),
                                  fake_phone="+43 660 " + str(int.from_bytes(h[2:5], "big") % 9000000 + 1000000))
        if email: self.people[k]["emails"].add(email.lower())
        if phone: self.people[k]["phones"].add(phone)

    def replacements(self):
        """(pattern, replacement, entity type) in longest-first order so 'Anna Keller' wins over 'Keller'."""
        out = []
        for p in self.people.values():
            (rf, rl), (ff, fl) = p["real"], p["fake"]
            fake_mail = f"{ff}.{fl}@example.org".lower()
            for e in p["emails"]: out.append((re.escape(e), fake_mail, "email"))
            for ph in p["phones"]: out.append((re.escape(ph), p["fake_phone"], "phone"))
            out += [(rf"{re.escape(rl)},\s*{re.escape(rf)}", f"{fl}, {ff}", "person"),
                    (rf"{re.escape(rf)}\s+{re.escape(rl)}", f"{ff} {fl}", "person"),
                    (rf"{re.escape(rf[0])}\.\s*{re.escape(rl)}", f"{ff[0]}. {fl}", "person"),
                    (rf"\b{re.escape(rf)}\b", ff, "person"), (rf"\b{re.escape(rl)}\b", fl, "person")]
        out += [(re.escape(o), f, "org") for o, f in ORGS.items()]
        return sorted(out, key=lambda t: -len(t[0]))


def treat(text, rules, counts, fname):
    """One pass over the text: every match is replaced once, so a fake value is never re-matched."""
    pat = re.compile("|".join(f"(?P<g{i}>{p})" for i, (p, _, _) in enumerate(rules)), re.I)

    def sub(m):
        i = int(m.lastgroup[1:])
        counts[(fname, rules[i][2])] = counts.get((fname, rules[i][2]), 0) + 1
        return rules[i][1]

    return pat.sub(sub, text)


def build_directory(src):
    d = Directory()
    for row in csv.DictReader(open(src / "hr_export.csv", encoding="utf-8")):
        d.add(row["name"], row["email"], row["phone"])
        d.titles |= set(row["title"].split())
        if row["manager"]: d.add(row["manager"])
    for f in src.glob("*.eml"):  # From/To headers carry "Name <address>"
        for name, addr in re.findall(r'"?([A-Z][\w. ]+?)"?\s*<([^>]+)>', f.read_text(encoding="utf-8")):
            d.add(name.strip(), addr)
    return d


def rebuild_pdf(src, dst, rules, counts):
    doc = fitz.open(src)
    for page in doc:
        text, done = page.get_text(), []
        for pat, rep, typ in rules:  # longest patterns first; skip a hit that overlaps one already treated
            for hit in set(re.findall(pat, text, flags=re.I)):
                for rect in page.search_for(hit):
                    if any(rect.intersects(r) for r in done):
                        continue
                    done.append(rect)
                    page.add_redact_annot(rect, text=rep, fontsize=9, fill=(1, 1, 1))
                    counts[(src.name, typ)] = counts.get((src.name, typ), 0) + 1
        page.apply_redactions()
    doc.save(dst)
    out = "".join(p.get_text() for p in fitz.open(dst))
    return out


def run(src=HERE / "corpus_in", dst=HERE / "corpus_out"):
    dst.mkdir(exist_ok=True)
    d = build_directory(src)
    rules, counts, outputs = d.replacements(), {}, {}
    files = sorted(p for p in src.iterdir() if p.is_file())
    for f in files:
        if f.suffix == ".pdf":
            outputs[f.name] = rebuild_pdf(f, dst / f.name, rules, counts)
        elif f.suffix == ".json":  # treat string values only, keep the structure
            data = json.loads(f.read_text(encoding="utf-8"))
            walk = lambda o: ({k: walk(v) for k, v in o.items()} if isinstance(o, dict) else
                              [walk(v) for v in o] if isinstance(o, list) else
                              treat(o, rules, counts, f.name) if isinstance(o, str) else o)
            new = walk(data)
            (dst / f.name).write_text(json.dumps(new, indent=2, ensure_ascii=False), encoding="utf-8")
            outputs[f.name] = json.dumps(new)
        else:
            new = treat(f.read_text(encoding="utf-8"), rules, counts, f.name)
            (dst / f.name).write_text(new, encoding="utf-8")
            outputs[f.name] = new
    return d, files, counts, outputs


def report(d, files, counts, outputs, dst=HERE / "corpus_out"):
    leaks = []
    for name, text in outputs.items():
        for p in d.people.values():
            for term in [*p["real"], *p["emails"], *p["phones"]]:
                if len(term) > 2 and re.search(re.escape(term), text, re.I): leaks.append((name, term))
    known = {w for p in d.people.values() for w in (*p["real"], *p["fake"])} | d.titles
    review = sorted({(n, m) for n, t in outputs.items() for m in re.findall(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b", t)
                     if not set(m.split()) & known and m not in ORGS.values()})
    outs = sorted(p.name for p in dst.iterdir())
    assert [f.name for f in files] == outs, "file counts do not tie from ingest to delivery"
    assert len(d.used) == len(d.people), "two identities share one fake"
    assert not leaks, f"originals left in output: {leaks}"
    lines = ["# Reconciliation report (synthetic corpus)", "",
             f"- Files in: {len(files)}. Files out: {len(outs)}. Same names and formats: yes.",
             f"- Identities found: {len(d.people)}. Distinct fakes: {len(d.used)}.", "",
             "| file | persons | emails | phones | orgs |", "| --- | --- | --- | --- | --- |"]
    for f in files:
        lines.append(f"| {f.name} | " + " | ".join(str(counts.get((f.name, t), 0)) for t in ("person", "email", "phone", "org")) + " |")
    lines += ["", f"Residual check: 0 original names, emails or phone numbers found in the output ({len(leaks)} leaks).", "",
              "## Review list: capitalised names the pipeline did not recognise", ""]
    lines += [f"- {n}: {m}" for n, m in review] or ["- none"]
    lines += ["", "## Limits", "- The directory comes from the structured HR export and email headers. A person who appears only",
              "  in free text is not found by this demo. The review list above is how such a miss gets caught.",
              "- Replacement is by pattern; a production run would add a trained entity model and annotator checks."]
    (HERE / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(*run()))
