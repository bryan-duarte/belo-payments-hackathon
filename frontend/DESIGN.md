# Belo Agent Console: Style Reference

Ported from the blinka-hackathon console ("ink on marble"), adjusted for Belo.
The tokens live in `src/app/globals.css` (`@theme`); when this file and the CSS disagree, the CSS wins.

## Direction

A near-monochrome operations console. White canvas, obsidian ink for text and every filled
action, 1px hairlines at 12% ink, no shadows. Display headings use Source Serif 4 at weight 400
with -0.03em tracking; all UI text uses Inter at -0.02em.

## Tokens

| Token | Value | Role |
|---|---|---|
| `canvas` | `#ffffff` | Page and card background |
| `sunken` | `#f7f7f7` | Hover wash, skeletons, inactive fills |
| `line` | `rgb(1 1 16 / 0.12)` | Hairline borders and dividers |
| `ink` | `#010110` | Text, filled buttons, focus rings |
| `ink-hover` | `#22222a` | Hover on filled buttons |
| `muted` | `#73737c` | Helper text, timestamps |
| `belo` | `#5b3df5` | Belo accent. Link hover only. Swap for the official Belo brand value. |

## Shapes

- Buttons and tags: pill (`rounded-full`).
- Cards, inputs, panels: 8px (`rounded-lg`).
- No other radius values.

## Status (verdicts and operation states)

No extra hues. States stay in ink and are told apart by fill, outline and copy:

| State | Treatment |
|---|---|
| Executed / pass | Filled ink tag, white text |
| Pending approval / review | 1px ink outline tag |
| Blocked / rejected / failed | Sunken fill, ink text, label always spelled out |

## Do

- Spell out every state in words; never rely on the treatment alone.
- Keep money as strings from the API and format them with `formatMoney`.
- Inline errors next to the control that failed, with `role="alert"`.

## Don't

- No drop shadows, no gradients, no second accent color.
- No em-dashes or en-dashes in UI copy.
