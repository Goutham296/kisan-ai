---
name: "Kisan AI — Telugu-First Voice Commerce"
description: "High-contrast, accessible, mobile-first design system for Kisan AI, a Telugu-first voice-powered business assistant for Indian small shopkeepers."
---

## Overview

Kisan AI is a **Telugu-first, voice-powered business assistant** built for Indian small shopkeepers, starting with a tea powder wholesale and retail pilot in Sircilla, Telangana. The design language is **Tactile Modern Utility**: calm, high-contrast, clutter-free, and engineered for users with limited technical literacy operating in bright shop environments.

Every screen prioritizes **one dominant focal action** (such as the large microphone button on Home), **48px+ touch targets**, **legible Telugu typography** paired with crisp English subtitles and tabular numbers, and **zero decorative gradients, glassmorphism, or excessive motion**.

## Colors

The palette draws from deep tea-leaf forest greens (`#003930`, `#0F5146`) on a warm, glare-free ivory-tinted canvas (`#F8FAF7`) with pure white (`#FFFFFF`) elevated cards. Status colors are strictly semantic—used only for order progress, low-stock alerts, demo mode banners, and error/retry states.

- **Primary (`#003930` / `#0F5146`)**: Deep tea-leaf emerald for primary actions, active navigation, and the central voice microphone trigger.
- **Secondary (`#4D635D`)**: Muted sage-slate for supporting controls, filter chips, and secondary metadata.
- **Header (`#0B2528`)**: Deep forest-slate top bar matching the established Kisan AI identity, anchoring the brand mark and language toggle.
- **Semantic Status**: Clear, accessible amber (`#92400E` on `#FEF3C7`) for Demo Mode and Low Stock warnings; emerald (`#14532D` on `#DCFCE7`) for Ready/Success; and crimson (`#BA1A1A` on `#FFDAD6`) for Errors and Cancel actions.

```yaml
colors:
  header-bg: "#0B2528"
  on-header: "#FFFFFF"
  success: "#14532D"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#92400E"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  info: "#075985"
  on-info: "#FFFFFF"
  info-container: "#E0F2FE"
  on-info-container: "#0C4A6E"
  light:
    primary: "#003930"
    on-primary: "#FFFFFF"
    primary-container: "#0F5146"
    on-primary-container: "#FFFFFF"
    primary-tint: "#E6F4F0"
    on-primary-tint: "#003930"
    secondary: "#4D635D"
    on-secondary: "#FFFFFF"
    secondary-container: "#CDE5DD"
    on-secondary-container: "#191C1B"
    tertiary: "#522417"
    on-tertiary: "#FFFFFF"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F8FAF7"
    on-background: "#191C1B"
    surface: "#F8FAF7"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F2F4F2"
    surface-container: "#ECEEEC"
    surface-container-high: "#E7E9E6"
    on-surface: "#191C1B"
    on-surface-variant: "#404946"
    outline: "#707976"
    outline-variant: "#BFC9C5"
  dark:
    primary: "#96D2C4"
    on-primary: "#00382F"
    primary-container: "#0F5146"
    on-primary-container: "#FFFFFF"
    primary-tint: "#15362F"
    on-primary-tint: "#B2EFDF"
    secondary: "#B4CCC4"
    on-secondary: "#1F342F"
    secondary-container: "#384D48"
    on-secondary-container: "#E1E3E1"
    tertiary: "#FEB5A0"
    on-tertiary: "#502316"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#111413"
    on-background: "#E1E3E1"
    surface: "#111413"
    surface-container-lowest: "#0C0F0E"
    surface-container-low: "#191C1B"
    surface-container: "#1D201F"
    surface-container-high: "#272B29"
    on-surface: "#E1E3E1"
    on-surface-variant: "#BFC9C5"
    outline: "#89938F"
    outline-variant: "#404946"
```

## Typography

Telugu script requires generous line heights (`1.45`–`1.55`) and open glyph spacing so vowel signs (*matras*) never collide. **Noto Sans Telugu** serves as the primary body and Telugu UI typeface, paired with **Archivo** for crisp English headings and large numeric metrics, and **Spline Sans Mono** for order IDs, quantities, and PINs.

```yaml
typography:
  display-lg:
    fontFamily: "Archivo"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 42px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Archivo"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Noto Sans Telugu"
    fontSize: 24px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Noto Sans Telugu"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 28px
    letterSpacing: 0px
  title-md:
    fontFamily: "Noto Sans Telugu"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Noto Sans Telugu"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Noto Sans Telugu"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Noto Sans Telugu"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Noto Sans Telugu"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Spline Sans Mono"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Mobile-first **Fluid Grid** (`390px` base viewport, scaling cleanly to `768px` tablet and `1280px` desktop) built on a strict **4px / 8px** spacing scale. Page margins are `16px` on mobile, with `12px`–`16px` gaps between cards and `16px` internal card padding. All interactive touch targets (buttons, nav tabs, filter chips, restock controls) maintain a minimum `48px` height (`min-h-[48px]`).

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 12px
  gutter-lg: 16px
  gutter-xl: 24px
  section: 32px
  page-margin: 16px
```

## Elevation & Depth

Kisan AI uses **Tonal Surface Layering + Crisp 1px Outlines** instead of heavy drop shadows. The page canvas sits on `surface` (`#F8FAF7`), primary cards sit on `surface-container-lowest` (`#FFFFFF`) with a subtle `1px solid` border in `outline-variant` (`#BFC9C5`), and nested product/quote rows sit on `surface-container-low` (`#F2F4F2`). Only the primary floating microphone button and active bottom navigation bar use a light, crisp shadow for tactile separation.

## Shapes

Friendly, approachable, and structured corners that feel practical rather than playful. Cards use `16px` (`rounded-lg`), primary buttons and inputs use `12px` (`rounded-md`), status pills and quick chips use `full` (`9999px`), and nested inner item rows use `10px`–`12px`.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is minimal, fast, and strictly functional—never decorative. State transitions (button press, tab switch, chip selection) complete in `120ms`. Voice recording uses a clean, single-ring opacity/scale pulse only when actively listening.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Telugu-first, Bilingual Clarity**: Every primary heading, navigation label, status badge, and CTA is in natural, everyday spoken Telugu (e.g., *మాట్లాడటానికి ఇక్కడ నొక్కండి*, *సిద్ధమైంది*, *+ 5 కేజీ జమ చేయి*), paired with concise English subtitles for product names and order IDs where shopkeepers or judges benefit from bilingual clarity.
- **Action-oriented Labels**: Buttons name the exact outcome (*పిన్ సేవ్ చేసి లోపలికి వెళ్ళండి*, *తనిఖీ చేయి*, *ఆర్డర్ నిర్ధారించు*), never generic "OK" or "Submit".
- **Do's and Don'ts**:
  - **Do** keep navigation limited to the 5 core tabs (`హోమ్`, `ఆర్డర్లు`, `ప్యాకింగ్`, `స్టాక్`, `నా షాపు`) in a persistent bottom bar on mobile.
  - **Do** use `tabular-nums` on all weights (`kg`, `g`), packet counts, and order IDs.
  - **Don't** use decorative gradients, glassmorphism (`backdrop-blur`), or multi-step hidden menus.
  - **Don't** invent business revenue metrics or unrelated features; stick strictly to orders, packing, stock, and shop catalog.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
