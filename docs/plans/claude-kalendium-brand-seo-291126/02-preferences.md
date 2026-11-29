# User Preferences & Decisions

### Name and logo
**A:** Kalendium, logo concept 08 "Dot Matrix", Poppins, flat, DESIGN.md palette (Bryan, 2026-11-29). Wordmark is lowercase "kalendium" in Poppins 500.

### Scope
**A:** Use the logo across the app (nav, footer, sign in, console) and configure SEO (Bryan, 2026-11-29).

### Details decided while building
- Site URL comes from `NEXT_PUBLIC_SITE_URL`; there is no production domain yet. Fallback is `http://localhost:3000`.
- Only `/` and `/login` are public and indexable. Console and onboarding routes are disallowed in robots.txt.
- Theme color is white (`#ffffff`) to match the nav bar and page background.

### Dot Matrix across the app
**A:** Apply the Dot Matrix concept to the whole brand: icons, titles and design personality (Bryan, 2026-11-29). A plan card listed four parts (agent working, titles and eyebrows, dot icons, grid of days texture); all four are built.
- Console nav icons stay as line icons: the console is usability first, and a 5x5 grid is not readable at 18px.
- Each grid has at most one violet day, so violet keeps its meaning of "today" or "needs you".
