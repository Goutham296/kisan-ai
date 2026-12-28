# Kisan AI — Research & Feasibility

**Event:** Gemini 4 Sprints Hyderabad (Dec 28–29, 2026)  
**Track:** Open Innovation • AI for India  
**Project:** Kisan AI — Telugu voice-powered business assistant for Bharat  
**First Real-World Pilot:** Father's tea powder retail & wholesale shop in Sircilla, Telangana

---

## 1. Problem Statement
Small-business owners and shopkeepers across Bharat (kirana, retail, wholesale, agro, and specialty shops) handle phone orders, stock checks, and packing queues manually while serving walk-in customers.

- **Language barriers:** English-first business tools add friction to everyday digital tasks for Telugu-speaking shopkeepers.
- **Manual operational overload:** Verbal orders, stock checks, and packing priorities compete for attention.
- **Core opportunity:** Turn familiar spoken Telugu instructions (including Telugu–English code-mixed speech) into structured, owner-confirmed business actions — designed as a general assistant for small businesses across Bharat, validated first on a real tea powder business in Sircilla, Telangana.

## 2. Target Users
- **Primary (General):** Telugu-speaking small-business owners and shopkeepers across Bharat operating primarily on smartphones.
- **First Pilot & Validation Environment:** Father's tea powder retail & wholesale business in Sircilla, Telangana selling:
  1. Lamsa Mix Tea Powder (`లమ్సా మిక్స్ టీ పొడి`)
  2. Regular Tea Powder (`రెగ్యులర్ టీ పొడి`)
  3. Elachi Flavour Tea Powder (`యాలకుల ఫ్లేవర్ టీ పొడి`)
  4. Chocolate Flavour Tea Powder (`చాక్లెట్ ఫ్లేవర్ టీ పొడి`)
  5. Biscuit Flavour Tea Powder (`బిస్కెట్ ఫ్లేవర్ టీ పొడి`)
  6. Green Tea Packets (`గ్రీన్ టీ ప్యాకెట్లు`)
- **Secondary:** Packing staff managing retail (`250 g`, `500 g`, `1 kg`), bulk wholesale, and discrete packet fulfillment.

## 3. Existing Solutions and Limitations
- **English-first POS / Billing apps:** Form-heavy UIs and English-centric menus slow down peak shop operations.
- **WhatsApp / voice notes & paper registers:** Unstructured, prone to missed orders, no deterministic packet-count or stock updates.
- **Generic voice assistants:** Weak on Telugu–English code-mixing, shop-specific product flavours, and human-in-the-loop order confirmation.

## 4. Proposed Innovation
A **general, catalog-driven, human-in-the-loop Telugu voice-to-action workflow** preserving the shortlisted PPT flow (**Speak → Understand → Confirm → Act**):

1. **Configurable Business Profile & Owner-Managed Catalog:** Any shopkeeper can configure their business profile, add/edit/deactivate products, set units, prices, stock levels, and supported packet sizes without rewriting code.
2. **Speak:** Owner speaks in Telugu, Tenglish, or English (or uses text / manual fallback).
3. **Understand:** Gemini receives the active business profile + catalog (with Telugu names and pronunciation aliases) and returns strict Pydantic structured outputs, flagging unsupported products or ambiguous flavours/packet sizes for clarification.
4. **Confirm:** Owner reviews or edits proposed customer, order type (retail/wholesale), product, quantity, and deterministic packet count before any write occurs.
5. **Act:** Backend validates stock, blocks duplicate confirmations, deducts inventory atomically, and updates the live packing board (`Pending` → `Packing` → `Ready` → `Dispatched`).

## 5. Gemini Capabilities Required
- **Official SDK:** `google-genai >= 3.8.0` (`client.interactions.create`, `store=False`).
- **Model:** Configurable via `GEMINI_MODEL`, defaulting to verified free-tier `gemini-helium`.
- **Multimodal Audio + Structured Outputs:** Native audio understanding + Pydantic JSON schema grounded in the active shop catalog.

## 6. Technical Feasibility & Cost (₹0 Personal Spend)
- Local development uses SQLite (`STORAGE_BACKEND=sqlite`) with zero cloud cost.
- Production Cloud Run + Firestore Native adapter (`STORAGE_BACKEND=firestore`) is ready for organizer-provided GCP credits / Always Free tier.

## 7. Risks and Limitations
- **Noisy environments / flavour confusion:** Mitigated by catalog-grounded Telugu aliases, ambiguity clarification flags, and mandatory owner confirmation.
- **Synthetic demo data:** Seeded pilot stock levels and sample orders are explicitly labeled `DEMO`, and actual shop prices / green tea packet weights are never invented (`unit_price_inr` defaults to unset until configured by the owner).
- **Rate limits & API key availability:** Live Gemini endpoints honestly return HTTP `503` until `GEMINI_API_KEY` is configured; manual order workflows remain functional.
