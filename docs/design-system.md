# Seamline design system (Step 3)

"Seamline" is a working name, set by the `SITE_NAME` environment variable. Check that the
name and domain are free before you buy anything (see "Name ideas" below).

Source of truth: `static/src/input.css` (Tailwind CSS v4 `@theme` tokens and `@utility` components).
Print documents use their own stylesheet: `static/css/resume-print.css` (WeasyPrint-only CSS).

## The idea

Seamline is a tailoring word, and the app comes from Dhaka: indigo dye, muslin and jamdani weaving. Loose
threads gather, weave themselves into a resume, unravel, and weave it again for another job. The same threads
show every score in the app: tangled at 0, straight at 100. That is the one bold thing; the rest stays quiet.

## Colour

| Role | Token | Hex | Used for |
|---|---|---|---|
| Primary | `primary-600` | #4338C9 | main buttons, focus ring |
| Primary dark | `primary-700` | #352CA6 | links, button hover |
| Primary tint | `primary-50` / `primary-800` | #F1F1FD / #28217F | selected tabs, info chips |
| Vat | `primary-950` | #13103F | the loom (hero, closing band), the desk under the preview, Premium |
| Marigold | `marigold-400` / `marigold-300` | #FFB627 / #FFCC5C | the one bright thread: what fits the job, and the main button on indigo |
| Muslin | `muslin` | #F4F5FB | quiet sections |
| Accent | `accent-700` | #0F766E | academic side, success ticks, accent buttons |
| Accent tint | `accent-50` / `accent-800` | #F0FDFA / #115E59 | academic chips |
| Text | `ink-900` / `ink-700` | #0F172A / #334155 | body / secondary text |
| Muted | `ink-500` | #64748B | icons, input borders; text only on white or ink-50 |
| Lines | `ink-200` / `ink-300` | #E2E8F0 / #CBD5E1 | card borders, dividers (decorative) |

Tailoring states. Colour is never the only signal:

| State | Background / text | Second signal |
|---|---|---|
| Added text | #DCFCE7 / #166534 | underline, screen-reader label "added text" |
| Removed text | #FEE2E2 / #991B1B | strikethrough, label "removed text" |
| Suggested keyword | #FEF08A / #713F12 | dotted underline |
| Matched keyword | #F0FDF4 / #166534 | check-circle icon |
| Weak keyword | #FEF3C7 / #92400E | alert-circle icon |
| Missing keyword | #FEF2F2 / #991B1B | x icon |

## Contrast (WCAG 2.2 AA, Web Content Accessibility Guidelines), checked 2026-12-14

Run `python scripts/check_contrast.py` to re-check. Results:

- Pass: every text pair in use, from 4.55:1 (ink-500 on ink-50) to 17.85:1 (ink-900 on white).
  All six tailoring pairs are between 6.37:1 and 7.60:1.
- Fail, so not used: white text on accent-600 (3.74:1), so accent buttons use accent-700 (5.47:1).
  Input border ink-400 (2.56:1), so inputs use ink-500 (4.76:1). Ink-500 text on ink-100 (4.34:1),
  so muted text goes on white or ink-50 only.

## Type

- Headings: Anek Latin and Anek Bangla (one family drawn for both scripts), self-hosted, `font-display`.
- Screen: Inter (400, 500, 600, 700) and Noto Sans Bengali (400, 700), self-hosted `woff2` in
  `static/fonts/web/`. Bengali is loaded only for Bengali characters (`unicode-range`).
- Print (PDF): Inter and Noto Sans Bengali for sans templates, Noto Serif and Noto Serif Bengali
  for Classic and Academic, in `static/fonts/print/`. All under the SIL Open Font License (OFL).
- Sizes: body 16 px on screen (inputs 16 px so phones do not zoom), 10 pt in documents.

## Components

`btn-primary`, `btn-accent`, `btn-ghost`, `btn-sm` (all at least 44 px tall, 36 px for small),
`card`, `input`, `label`, `eyebrow`, `chip`, `chip-match`, `chip-weak`, `chip-miss`,
`diff-add`, `diff-del`, `kw`, `paper`, `container-page`.

## Icons and logo

- Icons: Lucide (ISC licence), inlined with `{% icon "name" "classes" %}` from
  `apps/core/templatetags/ui.py`. Decorative unless given `label=`.
- Logo mark: `templates/partials/logo.html`, an indigo rounded square with a white page and a
  dashed teal "seam". Works from 24 px.

## Motion

- `static/js/loom.js`: the threads. They stop off screen and in hidden tabs, there's a Pause motion button, and
  people who set "reduce motion" on their device get a still picture.
- `animate-slide-in` and `animate-pop` for answers to a press. Nothing else moves by itself.

## Accessibility rules

Visible focus ring on everything; real tab lists and radio groups for toggles; skip link;
every icon-only button has a label; touch targets 44 px; no information in colour alone;
`lang="bn"` on Bangla passages so screen readers switch voice.

## Name ideas (unchecked)

Seamline, Fitwise, Tailorly, Résumé Loom, CVcraft. None of the names or domains has been
checked for availability or trademarks. Check on your registrar and in a trademark search before
you choose.

## Mockups

`python manage.py render_mockups` writes `mockups/dist/` from `templates/mockups/`.
