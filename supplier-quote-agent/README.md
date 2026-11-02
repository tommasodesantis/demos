# Supplier quote agent with a human approval gate

A demo of where an agent acts alone and where it hands over to a person. It reads supplier quotes, matches each to a demand list, scores risk with explicit rules, drafts a reply, and holds every draft until it is approved. **The suppliers, products and prices are invented. There is no model call in this demo.** The control flow, the rules and the trace are the point; the extraction step is marked `LLM` in `agent.py` and returns the same shape a structured-output call would.

```
python agent.py     # reads quotes/, demand.json, writes drafts/, sent/ and trace.jsonl
```

## What happens on the four sample quotes
| Quote | Result |
| --- | --- |
| a (amoxicillin, matches) | low risk, approved in batch |
| b (oral rehydration salts, matches) | low risk, approved in batch |
| c (paracetamol, 60 days against a 45 day target) | high risk: held for a person |
| d (wrong pack, price over 20% above reference, WHO-PQ not stated) | high risk: the gate refuses it in the batch and it waits for a named approver |

## Design choices
- **Rules, not vibes, decide the checkpoint.** Pack, price against a reference, lead time and a required certification each raise a named flag. A flag makes the draft high risk and the draft text asks the supplier about exactly that flag.
- **Approval is a separate step.** `approve()` moves low-risk drafts in a batch and refuses a high-risk one unless a person is named and `allow_high` is set. Nothing is emailed; "send" moves a file.
- **Everything is traced.** `trace.jsonl` records extract, match, assess, draft, refused and sent for each quote, so a failure can be debugged from the log after the run.
- **A self-check in `__main__`** asserts that the high-risk draft stayed behind and the low-risk ones went through.

## Where it stops
- Extraction is a regex on a fixed layout. Real quotes arrive as PDFs, spreadsheets and free text, which is where a model earns its place; the rules after it stay as they are.
- Matching uses string similarity. A production version would match on product codes.
- No monitoring beyond the trace file, no deployment, no real mailbox.
