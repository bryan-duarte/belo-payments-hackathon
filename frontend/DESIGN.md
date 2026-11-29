# Frontend design

The design system for this frontend is the root [`DESIGN.md`](../DESIGN.md): the top part for the landing page, the "Console adaptation" section for the console, and "Product imagery" for images.

The tokens live in `src/app/globals.css` (`@theme`) and the shared console classes in `src/components/console/styles.ts`. When the docs and the CSS disagree, the CSS wins and the doc must be fixed.

The product is Kalendium. The logo is `src/components/brand/Wordmark.tsx` (Dot Matrix mark plus the lowercase name); the mark alone is `KalendiumMark.tsx`. Icons and share images live in `src/app/` (favicon, icon, apple-icon, opengraph-image, twitter-image) and `public/brand/`.
