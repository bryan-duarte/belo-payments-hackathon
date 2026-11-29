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
- Files touched outside branding and SEO: none. Callers of `Wordmark` stay as they are, which keeps the diff clear of PR #29.
