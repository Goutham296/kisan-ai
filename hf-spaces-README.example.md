---
title: Kisan AI — Telugu Voice Business Assistant
emoji: 🎙️
colorFrom: green
colorTo: gray
sdk: docker
app_port: 8080
pinned: false
---

# Kisan AI (Hugging Face Spaces Zero-Cost Docker Fallback)

1. Create a new Space on https://huggingface.co/new-space with **SDK: Docker (Blank)** and **Hardware: CPU basic (2 vCPU, 16 GB RAM — Free)**.
2. Push this repository (using this YAML header at the top of `README.md` in the Space repo).
3. In **Space Settings → Variables and secrets**, set:
   - Secret `GEMINI_API_KEY` = your authorized Gemini API key
   - Secret `OWNER_PIN_HASH` = PBKDF2-SHA256 hash generated via `python3 -c "from app.services.auth_service import hash_pin; print(hash_pin('YOUR_6_DIGIT_PIN'))"`
   - Secret `SESSION_SIGNING_KEY` = 64-char random hex (`python3 -c "import secrets; print(secrets.token_hex(32))"`)
   - Variable `APP_ENV` = `production`
   - Variable `STORAGE_BACKEND` = `sqlite`
   - Variable `COOKIE_SECURE` = `true`
   - Variable `GEMINI_MODEL` = `gemini-3.5-flash-lite`
4. Space serves on HTTPS automatically (enabling mobile microphone + PWA install). Note: free Space local disk is ephemeral on sleep/restart — ideal for Judge Demo Mode; use Google Cloud Run + Firestore for persistent shop production.
