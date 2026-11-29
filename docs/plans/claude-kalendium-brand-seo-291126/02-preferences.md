# User Preferences & Decisions

### Name and logo
**A:** Kalendium, logo concept 08 "Dot Matrix", Poppins, flat, DESIGN.md palette (Bryan, 2026-11-29). Wordmark is lowercase "kalendium" in Poppins 500.

### Scope
**A:** Use the logo across the app (nav, footer, sign in, console) and configure SEO (Bryan, 2026-11-29).

### Details decided while building
- Site URL comes from `NEXT_PUBLIC_SITE_URL`; there is no production domain yet. Fallback is `http://localhost:3000`.
- Only `/` and `/login` are public and indexable. Console and onboarding routes are disallowed in robots.txt.
- Theme color is white (`#ffffff`) to match the nav bar and page background.
