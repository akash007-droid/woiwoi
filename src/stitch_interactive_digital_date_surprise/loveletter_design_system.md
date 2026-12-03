---
name: "LoveLetter — Soft Editorial Romance"
description: "An intimate, tactile editorial romance design system pairing warm cream paper surfaces, deep burgundy serif typography, blush pink cards, and champagne gold accents for a 9-page digital date surprise."
---

## Overview

**LoveLetter** is an intimate, mobile-first digital keepsake designed for a partner to customize and share a 9-page romantic date surprise. Its visual language draws from **Soft Editorial Romance** and **Tactile Paper Stationery**: warm cream letterpress paper (`#FFF8F5`), deep burgundy ink (`#3D1E26`), blush pink keepsake cards (`#FCE8EC`), champagne gold foil accents (`#D4AF37`), and a deeper rose evening shift (`#E8A5B3`) for late-chapter flirty moments.

The interface balances editorial poise with playful interactivity—Polaroid photo frames, golden-ticket invitations, mystery envelopes, 3D flip-cards, and celebratory heart bursts—while keeping every screen airy, legible, and effortless to customize in Edit Mode.

## Colors

The palette anchors on **Warm Cream** (`#FFF8F5`) for the primary canvas and **Deep Burgundy** (`#3D1E26`) for primary ink and high-emphasis actions. **Blush Pink** (`#FCE8EC`) defines soft editorial cards, **Gold Accent** (`#D4AF37`) highlights keepsake borders, tickets, and milestones, and **Rose Evening** (`#E8A5B3`) deepens the mood for Chapter 7's evening theme.

```yaml
colors:
  warm-cream: "#FFF8F5"
  deep-burgundy: "#3D1E26"
  blush-pink: "#FCE8EC"
  gold-accent: "#D4AF37"
  rose-evening: "#E8A5B3"
  gold-tint: "#FFEFCC"
  rose-deep: "#854F5B"
  light:
    primary: "#3D1E26"
    on-primary: "#FFFFFF"
    primary-container: "#FCE8EC"
    on-primary-container: "#3D1E26"
    secondary: "#854F5B"
    on-secondary: "#FFFFFF"
    secondary-container: "#E8A5B3"
    on-secondary-container: "#3D1E26"
    tertiary: "#735C00"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#D4AF37"
    on-tertiary-container: "#241A00"
    surface: "#FFF8F5"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#FCE8EC"
    surface-container: "#F9DCE2"
    surface-container-high: "#F0DEE0"
    on-surface: "#3D1E26"
    on-surface-variant: "#613D45"
    outline: "#827476"
    outline-variant: "#D4C2C5"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
```

## Typography

**Playfair Display** brings classic literary warmth and editorial romance to headlines, quotes, and card titles. **Plus Jakarta Sans** provides crisp, contemporary legibility for body notes, quiz choices, countdowns, and Edit Mode controls. Every level above `32px` includes a `-mobile` counterpart for `390px` viewports.

```yaml
typography:
  display-lg:
    fontFamily: "Playfair Display"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 46px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Playfair Display"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Playfair Display"
    fontSize: 34px
    fontWeight: 600
    lineHeight: 42px
    letterSpacing: -0.25px
  headline-lg-mobile:
    fontFamily: "Playfair Display"
    fontSize: 26px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: 0px
  headline-md:
    fontFamily: "Playfair Display"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Playfair Display"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: 0px
  title-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0.1px
  label-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.4px
```

## Layout & Spacing

Designed mobile-first at `390px` width using a single-column **Fluid Grid** with `20px` horizontal page padding and a consistent `4px`/`8px` spacing rhythm. Every screen shares the same top navigation bar (`Page X of 9` progress indicator + `Edit Mode` pill toggle) and a grounded bottom `Next` (or `Start` / `Confirm Date & Send a Kiss`) primary action area so the 9-page journey feels like turning pages in a physical keepsake book.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 20px
```

## Elevation & Depth

Hierarchy is expressed through **tonal paper layering** and **delicate gold or rose-tinted hairlines** rather than heavy drop shadows. Polaroid frames and interactive flip-cards use a soft, warm burgundy-tinted ambient shadow (`0 10px 28px -8px rgba(61, 30, 38, 0.12)`) so they feel like physical photographs and stationery resting on cream paper.

## Shapes

Corners are soft and romantic: `16px`–`24px` on keepsake cards and envelopes, `4px`–`8px` on Polaroid photo inner cutouts to mimic real instant-film prints, and `9999px` pill geometry for primary buttons, progress bars, and the Edit Mode toggle.

```yaml
rounded:
  sm: 6px
  DEFAULT: 12px
  md: 16px
  lg: 20px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is gentle, tactile, and romantic: floating hearts drift upward with subtle opacity fades, mystery envelopes and 3D flip-cards turn smoothly (`transform` + `opacity` only), and celebratory heart bursts/confetti respond immediately to taps. All animations honor `prefers-reduced-motion`.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  card-flip:
    duration: 500ms
    delay: 0ms
    timingFunction: cubic-bezier(0.22, 1, 0.36, 1)
  heart-float:
    duration: 3200ms
    delay: 0ms
    timingFunction: ease-in-out
```

## Voice & Content Strategy

- **Tone of voice:** Warm, sincere, affectionate, and playfully flirty in the final chapters—never stiff, generic, or overly formal.
- **Capitalisation:** Title Case for editorial headings and primary action buttons; sentence case for personal notes, quotes, and quiz prompts.
- **Action labels:** Clear, inviting verbs (`Start`, `Next`, `Tap for Heart Burst`, `Confirm Date & Send a Kiss`).
- **Edit Mode:** When toggled on, editable text fields and photo upload slots show subtle dashed gold outlines and clear tap-to-customize affordances without cluttering the romantic reading view.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Slider** → `@components/slider.html` — `slider-continuous`, `slider-discrete`, `slider-range`
- **Toggle** → `@components/toggle.html` — `toggle-standard`, `toggle-label`, `toggle-description`
