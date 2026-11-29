# Kalendium brand and SEO

## Overview

**Request**: Replace the "Product" placeholder wordmark with the Kalendium brand (Dot Matrix mark plus the lowercase "kalendium" wordmark) everywhere in the frontend, and set up complete SEO: favicon set, web manifest, Open Graph and Twitter cards with a generated image, title and description metadata, robots.txt, sitemap and theme color.

**Created**: 2026-11-29

**Stacked on**: PR #29 (`claude/apply-design-picks`). Rebase onto `main` after #29 merges.

## What

1. **Mark source.** `frontend/src/components/brand/KalendiumMark.tsx` draws the Dot Matrix mark: a 5x5 grid of days (64x64 viewBox, circles r=4.4 at 8, 20, 32, 44, 56) that draws a K, with one Signal Violet day. Light and dark tones use the canonical colors from the branding thread. The same pattern is saved as `public/brand/kalendium-mark.svg` and `public/brand/kalendium-mark-dark.svg`.
2. **Wordmark.** `Wordmark.tsx` keeps its file and its export, so no caller changes its import. It shows the mark plus "kalendium" in Poppins 500. A `tone` prop picks the dark version for the dark footer.
3. **Callers.** Landing nav, landing footer (dark tone), console side nav, sign in, onboarding and the Gmail callback page already use `Wordmark`; they pick up the brand with no other change. The footer column title "Product" is a section label, not the brand, and stays.
4. **Icons.** `app/favicon.ico` (16, 32, 48), `app/icon.svg` (follows the system light or dark scheme), `app/apple-icon.png` (180), and manifest icons in `public/brand/` (192, 512, maskable 512).
5. **Manifest.** `app/manifest.ts` with name, short name, description, start URL `/calendar`, white background and theme color, and the icons.
6. **Social cards.** `app/opengraph-image.png` and `app/twitter-image.png` (1200x630): the mark, the wordmark and the landing headline on white, with the violet day as the only accent.
7. **Metadata.** Root layout: `metadataBase` from `NEXT_PUBLIC_SITE_URL` (fallback `http://localhost:3000`), title default "Kalendium" with the template "%s | Kalendium", description, Open Graph and Twitter blocks (`summary_large_image`), `applicationName`, and a `viewport` export with the white theme color.
8. **Crawling.** `app/robots.ts` allows `/` and `/login` and disallows the signed-in console and onboarding routes. `app/sitemap.ts` lists `/` and `/login`. Both use the same site URL.
9. **Docs.** `frontend/DESIGN.md` names the brand and the mark files; `.env.example` documents `NEXT_PUBLIC_SITE_URL`.

## Why

Bryan named the product Kalendium and picked logo concept 08 "Dot Matrix". The app still shows a dashed placeholder box and has no icons or share cards, so links and tabs look unfinished.

## How the images are made

The PNG and ICO files are static assets rendered once from the SVG source with headless Chromium (Poppins from Google Fonts for the share card). They are committed as files, so the app has no new dependency and no runtime image generation.

## Impact

- Frontend only. No backend or migration changes. No new dependencies.
- Part 1 touches only branding and SEO files. Callers of `Wordmark` stay as they are.
- Part 2 makes small edits in landing, sign in, onboarding and inbox files that PR #29 also changes. Expect easy rebase conflicts if #29 changes the same lines.

## Part 2: Dot Matrix language across the app

Bryan asked (2026-11-29) to apply the Dot Matrix identity to the whole product, not only the logo: icons, titles and the design personality. The logo gallery says the grid "can animate as the agent works".

10. **Primitive.** `components/brand/DotMatrix.tsx` draws any grid of days on the logo geometry. `KalendiumMark`, `AgentWorking`, `DayRow` and `Eyebrow` use it.
11. **Agent working.** A 3x3 grid where the violet day walks from cell to cell. It replaces the Gmail callback spinner and shows on Scan now, on the accept button while it works, on live inbox rows, on working thread steps and next to "Waiting for the agent". CSS only, still with reduced motion.
12. **Titles.** Landing eyebrows start with a row of days. The hero title ends with a violet period (also on the share card). The four steps show a row of days as progress.
13. **Icons.** The ten landing feature and trust icons become 5x5 dot pictograms. Console nav icons stay as line icons for legibility.
14. **Texture.** A dot grid on the sign in page and a 7x5 month in the dark footer.
15. **Agent avatar.** The onboarding agent avatar and the landing chat preview use the mark.
16. **Docs.** Root `DESIGN.md` gets a "Dot Matrix language" section with these rules.
