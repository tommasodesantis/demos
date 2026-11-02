# Reconciliation report (synthetic corpus)

- Files in: 6. Files out: 6. Same names and formats: yes.
- Identities found: 4. Distinct fakes: 4.

| file | persons | emails | phones | orgs |
| --- | --- | --- | --- | --- |
| agreement.pdf | 2 | 1 | 1 | 2 |
| chat.json | 4 | 0 | 1 | 1 |
| hr_export.csv | 7 | 4 | 4 | 0 |
| mail_delay.eml | 5 | 2 | 1 | 3 |
| mail_invoice.eml | 6 | 2 | 1 | 1 |
| ticket.txt | 3 | 1 | 0 | 1 |

Residual check: 0 original names, emails or phone numbers found in the output (0 leaks).

## Review list: capitalised names the pipeline did not recognise

- mail_delay.eml: Petra Lang

## Limits
- The directory comes from the structured HR export and email headers. A person who appears only
  in free text is not found by this demo. The review list above is how such a miss gets caught.
- Replacement is by pattern; a production run would add a trained entity model and annotator checks.