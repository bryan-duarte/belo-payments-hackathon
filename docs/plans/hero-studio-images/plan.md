# Plan: studio-style landing images

Request (Bryan, 2026-11-29): replace the landing hero with a more professional image in the style of the Security section rings.

Choices made by Bryan:
- Hero: option 4, a frosted glass slab with dot beads, one violet bead, on a white base.
- How it works card: option 1, three dot-matrix glass tiles (white, graphite, violet) on a round pedestal.

Steps:
1. Generate six 16:9 4K options (openrouter `openai/gpt-image-2.5-flare`, solid white background, no cutout).
2. Lift the near-white background to `#ffffff` so the image meets the page canvas with no visible edge.
3. Hero: scale the render to 70% and place it on the right of a 3840x2160 white canvas, so it clears the headline.
4. How it works: center the render on a 3840x2160 white canvas, so `object-cover` crops only white.
5. Replace `hero-flow.webp` and `calendar-planes.webp` in place (same size, same paths).
6. Phone widths: crop the hero to a square on its right side (`max-lg:aspect-square object-cover object-right-top`).
7. Evidence in `docs/evidence/hero-studio-images/`.
