# Kisan AI — UI, Responsive & Browser Verification Results (Phase 4F)

**Run Date:** 2026-12-28 (IST)  
**Environment:** Simulated Desktop/Mobile Browser (Antigravity built-in Chromium webview) against live local server `http://127.0.0.1:8080/`  
**Disclosure:** Results below represent **simulated browser testing**. Physical Android/iOS handset testing (real hardware microphone, mobile Safari Add to Home Screen, and physical shop lighting) remains **`NOT VERIFIED`**.

---

## 1. Automated Frontend Tests (`node --test frontend/tests/*.test.mjs`)
- **Result:** **12 passed, 0 failed in 120.5ms**
  - `behavior.test.mjs` (4/4 PASS): `N2` DB-verified stock summary, `C2/C3` multi-line & no-UNKNOWN-preselect, `C4/N4` proposal key & stale-reply guard, `N3/N6` mic cleanup & double-tap lock.
  - `i18n.test.mjs` (3/3 PASS): 100% Telugu/English key parity, all 5 required Telugu nav labels, zero developer jargon.
  - `pwa-and-ui.test.mjs` (5/5 PASS): Valid standalone manifest + PNG icon signatures, SW never caches `/api/*` or non-GET, local Tailwind build (no CDN) + `Noto Sans Telugu`, Stitch `#003930`/`#0B2528`/`#F8FAF7` tokens + WCAG `:focus-visible` & `prefers-reduced-motion`, `PwaStatusBar` offline/install/iOS/update handling.

## 2. Production Build (`npm --prefix frontend run build`)
- **Command:** `tsc -b && vite build`
- **Result:** **PASS in 1.41s**
  - `dist/index.html`: 1.54 kB (gzip 0.70 kB)
  - `dist/assets/index-CiWFS-6u.css`: 23.05 kB (gzip 4.83 kB)
  - `dist/assets/index-B2TERuF0.js`: 243.61 kB (gzip 69.10 kB)

## 3. Live Browser Functional & Console Audit (`http://127.0.0.1:8080/`)
- **Console errors:** `0`
- **Failed network requests:** `0` (`9/9` initial requests returned HTTP `200 OK`)
- **Bilingual toggle & persistence:** Switched `తెలుగు` → `English`, reloaded page (`page.reload()`), confirmed `English` persisted via `localStorage`, switched cleanly back to `తెలుగు`.
- **5-Tab Navigation:** Verified `హోమ్`, `ఆర్డర్లు` (2 DEMO orders), `ప్యాకింగ్` (4 columns, 1 packing + 1 ready), `స్టాక్ వివరాలు` (all 6 tea powder pilot products with `నమూనా స్టాక్` badges), and `నా షాపు` (profile form, 6 products with 6 `మార్చు` Edit buttons, Add Product form, collapsed Diagnostics drawer).
- **Evidence Screenshot:** `evidence/stitch/integrated/home-desktop-1440-telugu.png`.

## 4. Responsive Viewport Audit (Simulated Browser)
Measured rendered bounding-box widths of `body`, `header`, and `main` against viewport width (`page.evaluate` is disabled in the browser sandbox):

| Viewport (W×H) | `body` width | `header` width | `main` width | Horizontal Overflow | Active Navigation | Status |
|---|---|---|---|---|---|---|
| **360×844** | 360px | 360px | 360px | None (`≤ 360px`) | Mobile bottom 5-tab bar | **PASS** |
| **390×844** | 390px | 390px | 390px | None (`≤ 390px`) | Mobile bottom 5-tab bar | **PASS** |
| **768×900** | 768px | 768px | 768px | None (`≤ 768px`) | Desktop top 5-tab bar | **PASS** |
| **1024×900** | 1024px | 1024px | 1024px | None (`≤ 1024px`) | Desktop top 5-tab bar | **PASS** |
| **1440×900** | 1440px | 1440px | 1152px | None (`≤ 1440px`) | Desktop top 5-tab bar | **PASS** |

## 5. WCAG 2.2 AA Contrast & Accessibility Check (Static Token Audit)
- Primary text `#191C1B` on `#F8FAF7` / `#FFFFFF`: **> 16:1** (exceeds 4.5:1 AA & 7:1 AAA).
- White `#FFFFFF` on `#003930` (primary emerald) and `#0B2528` (header): **> 12:1**.
- Secondary text `#404946` on `#FFFFFF` / `#F8FAF7`: **> 9:1**.
- Amber warning `#78350F` on `#FEF3C7`: **> 8:1**.
- Crimson error `#93000A` on `#FFDAD6` and `#FFFFFF` on `#BA1A1A`: **> 6:1**.
- Visible keyboard focus ring (`3px solid #0F5146`, `outline-offset: 2px`) and `aria-label` on icon-only buttons verified.
