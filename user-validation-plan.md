# Kisan AI — Real-Shopkeeper Validation Plan & Judge Demo Script

> **Status:** Prepared for upcoming live validation with my father in Sircilla, Telangana. **No real-user validation results are claimed yet.**

---

## 1. Real-Shopkeeper Validation Checklist (Father's Tea Powder Shop, Sircilla)
Before testing, configure real shop PIN & genuine prices/stock in the **Owner** session (never Demo Mode):

| # | Task (In Natural Telugu) | What to Measure | Observed Result |
|---|---|---|---|
| V1 | Sign in with 6-digit Owner PIN on smartphone (`360px`–`390px`) | Can he sign in without assistance? (Yes/No, seconds) | *Pending live test* |
| V2 | Record a retail voice order (e.g., 2 kg Lamsa Mix in 500 g packs) | Recording time (s), extraction correctness, edits needed | *Pending live test* |
| V3 | Record a wholesale bulk order (e.g., 10 kg Regular Tea bulk) | Extraction correctness, bulk vs. pack accuracy | *Pending live test* |
| V4 | Check available stock using Telugu voice (`లమ్సా టీ పొడి ఎంత స్టాక్ ఉంది?`) | Did he understand the Telugu stock card / audio readback? | *Pending live test* |
| V5 | Advance an order on `ప్యాకింగ్` (`పెండింగ్ → ప్యాకింగ్ → సిద్ధం`) | Tap accuracy & clarity of packet counts (`4 × 500 g`) | *Pending live test* |
| V6 | Cancel a test order in `ఆర్డర్లు` and verify stock restored | Understands confirmation dialog & stock reconciliation | *Pending live test* |
| V7 | Compare time to record 3 orders manually vs. Kisan AI voice | Manual seconds vs. Kisan AI seconds | *Pending live test* |

## 2. Short Judge Demonstration Workflow (2–3 Minutes)
1. **Open App & Enter Isolated Judge Demo Mode:** Tap **డెమో చూడండి (నమూనా డేటా)** — show the amber isolation banner proving real shop records remain private.
2. **Natural Telugu Voice Order (Slide 2 Flow):** Speak/submit: *"రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి."*
3. **Understand & Confirm:** Show Telugu confirmation card (`Ramesh Shop`, `Lamsa Mix Tea Powder`, `2 kg`, deterministic `4 × 500 g packs`), edit a field to show human-in-the-loop correction, tap **నిర్ధారించు**.
4. **Live Packing Board & Stock View:** Switch to **ప్యాకింగ్**, advance status in 1 tap, then open **స్టాక్ వివరాలు** to show automatic stock deduction (`20 kg → 18 kg`).
5. **Voice Stock Enquiry & Ambiguity Handling:** Ask *"లమ్సా టీ పొడి ఎంత స్టాక్ ఉంది?"* (shows `StockEnquiryCard`), then show an unsupported item (*"2 kg sugar"*) triggering polite Telugu clarification.
6. **General Bharat Scalability:** Open **నా షాపు** to show configurable Business Profile, Owner-Managed Product Catalog, and the separate **డెవలపర్ & జడ్జ్ డయాగ్నోస్టిక్స్** drawer.
