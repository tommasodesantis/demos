# Consistent pseudonymisation with a reconciliation report

A demo of one delivery step: take a mixed corpus, give each real person one consistent fake identity in every file, rebuild the files in their own format, and prove the counts tie. **All data is synthetic.**

```
python make_corpus.py      # writes corpus_in/: HR csv, two emails, a chat json, a ticket, a PDF
python pseudonymise.py     # writes corpus_out/ and report.md
```

## What it does
- Builds an identity directory from the structured sources (HR export, email headers). "Keller, Anna", "Anna Keller", "A. Keller", "Anna" and her email address all map to the same fake person, in every file.
- The fake is picked by an HMAC of the identity, so a rerun gives the same result and two people never share a fake. Change the secret per engagement.
- One regex pass per file, so a fake value is never matched again as an original. JSON keeps its structure, the CSV and emails stay text, the PDF is rebuilt by redaction with the layout kept.
- `report.md` shows files in and out, entities treated per file and type, a residual check (no original name, email or phone left in any output), and a review list of capitalised names it did not recognise.

## What the run shows
6 files in, 6 out, 4 identities with 4 distinct fakes, 0 leaks. The review list flags `Petra Lang`, a person who appears only in free text. The demo does not catch her, and says so. That list is where an annotator would look.

## Where it stops
- Free-text people need an entity model plus the review step. Here they only show up in the review list.
- The PDF keeps text positions but not the original fonts.
- Organisations come from a fixed list. A real corpus would build that list from the client's own systems.
