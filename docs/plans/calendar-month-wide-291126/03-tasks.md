# Tasks

- [x] Entry type model (`entryTypes.ts`): need, due, pay, charge, offer, review, done; labels, hints, colors, per-type status text, item-level status fix for offers/research.
- [x] Type color tokens in `globals.css` and the DESIGN.md exception.
- [x] `MonthGrid`: full-width month, chips with type icon + title (+ amount on 2xl), "+N más", day click and chip click.
- [x] `TypeFilter`: legend that doubles as filter.
- [x] `NeedsYou`: violet strip above the month.
- [x] `Agenda` side panel: new stats (Por pagar, Te necesitan, Programados), typed rows with status in words.
- [x] `CalendarScreen`: new page layout (header, strip, filter, month + side panel).
- [x] `ItemPanel`: type icon and fixed status label.
- [x] Evidence screenshots (desktop month, day, needs-you item, offer, filter, phone).

## Implementation notes
- Verified with `biome ci`, `next build`, and Playwright screenshots of the production build against a mocked API (fixed clock 2026-11-29, realistic December data).
- Paid entries show as "Pagado" (struck-through chip) and follow the "Vence" filter.
- On phones the chips collapse to type icons; the day list below gives the full names.
