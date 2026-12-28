# Kisan AI — Shortlisted PPT Traceability Matrix

| Shortlisted PPT Element | Slide | Implemented Evidence in `kisan-ai/` | Status |
|---|---|---|---|
| **Kisan AI — Telugu voice-powered business assistant for Bharat** | Slide 1 | General configurable `BusinessProfile` + Owner-Managed Catalog (`backend/app/routers/business.py`, `inventory.py`, `CatalogManager.tsx`). | Implemented |
| **Inspired by father's tea shop in Sircilla, Telangana** | Slide 1 | Default demo pilot profile with exact 6 tea products (`Lamsa Mix`, `Regular / సాధారణ టీ పొడి`, `Elachi`, `Chocolate`, `Biscuit`, `Green Tea Packets`), clearly labeled `DEMO`. | Implemented |
| **01 Speak (Telugu voice + manual fallback)** | Slide 2 & 3 | `VoiceRecorder.tsx` (`MediaRecorder` audio capture, Telugu/Tenglish text box, sample prompts, Manual Fallback form). | Implemented |
| **02 Understand (Gemini extracts customer, quantity, intent)** | Slide 2 & 3 | `gemini_service.py` (`google-genai` Interactions API + Pydantic `ParsedVoiceCommand` schema + active catalog grounding + stock enquiries). | Implemented (Live eval blocked on `GEMINI_API_KEY`) |
| **03 Confirm (Owner reviews or corrects proposed action)** | Slide 2 | `ConfirmationCard.tsx` + `StockEnquiryCard.tsx` (mandatory review/edit before DB mutation, edit & time-to-confirm telemetry, Telugu TTS readback). | Implemented |
| **04 Act (Save order; update packing queue & stock view)** | Slide 2 & 3 | Atomic SQLite & Firestore transactions (`sqlite_repo.py`, `firestore_repo.py`), deterministic `250g/500g/1kg`/bulk/packet math, `PackingBoard.tsx`, `InventoryView.tsx`, safe cancellation & stock reconciliation. | Implemented |
| **Mobile Web UI + Cloud Run/FastAPI + Firestore** | Slide 3 | Single-container `Dockerfile`, 5-section Telugu-first mobile UI (`360px`–`1440px` verified), `infra/setup.sh` prepared for `asia-south1`. | Local verified; Cloud Run deploy paused pending organizer credits |
| **Measure success (extraction accuracy, time to record, user corrections, real shop owner validation)** | Slide 3 | `MetricsBar.tsx` (in Diagnostics drawer), `gemini-evaluation-cases.json` (22 cases), `user-validation-plan.md`. | Ready for live key & father's validation |
