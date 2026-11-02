"""Writes a tiny synthetic company corpus to corpus_in/. Every name, address and number is invented."""
import json
from pathlib import Path

import fitz

out = Path(__file__).parent / "corpus_in"
out.mkdir(exist_ok=True)

(out / "hr_export.csv").write_text(
    "name,email,phone,manager,title\n"
    "Anna Keller,anna.keller@alpenwerk.example,+43 660 1234567,Bruno Maier,Head of Operations\n"
    "Bruno Maier,bruno.maier@alpenwerk.example,+43 660 7654321,,Managing Director\n"
    "Clara Weiss,clara.weiss@alpenwerk.example,+43 660 5550142,Bruno Maier,Account Manager\n"
    "David Roth,david.roth@alpenwerk.example,+43 660 5550177,Anna Keller,Logistics Planner\n", encoding="utf-8")

(out / "mail_delay.eml").write_text(
    'From: "Anna Keller" <anna.keller@alpenwerk.example>\nTo: "Bruno Maier" <bruno.maier@alpenwerk.example>\n'
    "Subject: Delivery delay at Northfield Logistics\n\n"
    "Hi Bruno,\n\nNorthfield Logistics confirmed the pallets for Alpenwerk GmbH will arrive two days late. "
    "Petra Lang at their depot says the truck broke down. Call me on +43 660 1234567 if you want to move the slot.\n\n"
    "Best,\nA. Keller\nKeller, Anna - Head of Operations\n", encoding="utf-8")

(out / "mail_invoice.eml").write_text(
    'From: "Clara Weiss" <clara.weiss@alpenwerk.example>\nTo: "Anna Keller" <anna.keller@alpenwerk.example>\n'
    "Subject: Invoice question\n\n"
    "Anna, the invoice from Northfield Logistics lists David twice. Can you check with D. Roth? "
    "You can also reach me at +43 660 5550142.\n\nClara Weiss\n", encoding="utf-8")

(out / "chat.json").write_text(json.dumps({"channel": "ops", "messages": [
    {"user": "David Roth", "text": "Anna asked me to rebook the Thursday slot, her number is +43 660 1234567."},
    {"user": "Clara Weiss", "text": "Bruno Maier approved it. Alpenwerk GmbH pays the extra day."}]}, indent=2), encoding="utf-8")

(out / "ticket.txt").write_text(
    "Ticket 4411, opened by Clara Weiss, assigned to D. Roth.\nCustomer: Northfield Logistics. "
    "Escalation contact: Maier, Bruno (bruno.maier@alpenwerk.example).\n", encoding="utf-8")

doc = fitz.open()
page = doc.new_page()
page.insert_text((72, 90), "Service agreement", fontsize=14)
page.insert_text((72, 130), "Between Alpenwerk GmbH, represented by Bruno Maier, and Northfield Logistics.", fontsize=10)
page.insert_text((72, 150), "Operational contact: Anna Keller, anna.keller@alpenwerk.example, +43 660 1234567.", fontsize=10)
doc.save(out / "agreement.pdf")
print("wrote", sorted(p.name for p in out.iterdir()))
