# Evidence: Kalendium brand and SEO

Screenshots of a production build (`next build` + `next start`) at 1440px and 390px wide, 2x scale.

Checks: `next build` passes (TypeScript included) and prerenders `/icon.svg`, `/apple-icon.png`, `/opengraph-image.png`, `/twitter-image.png`, `/manifest.webmanifest`, `/robots.txt` and `/sitemap.xml`. `biome check src` is clean.

The console and onboarding screenshots show a load error on purpose: the build ran on port 3100, which the local backend does not allow in CORS. Only the wordmark is under test there; the screens are unchanged from PR #29.

## Landing nav

![Landing nav with the Dot Matrix mark and the kalendium wordmark](evidence/01-landing-nav.png)

## Landing footer (dark tone)

![Dark footer with the dark tone of the mark](evidence/02-landing-footer.png)

## Sign in

![Sign in header](evidence/03-sign-in.png)

## Console side nav

![Console side nav](evidence/04-console-nav.png)

## Onboarding

![Onboarding header](evidence/05-onboarding.png)

## Landing on mobile

![Landing nav on mobile](evidence/06-landing-mobile.png)

## Share card (Open Graph and Twitter, 1200x630)

![Share card](evidence/07-share-card.png)

## Apple touch icon (180x180)

![Apple touch icon](evidence/08-apple-icon.png)

## Head tags on `/`

```html
<title>Kalendium | Your bills, paid on time from Belo</title>
<meta name="theme-color" content="#ffffff"/>
<link rel="manifest" href="/manifest.webmanifest"/>
<meta property="og:image" content="<SITE_URL>/opengraph-image.png?..."/>
<meta name="twitter:card" content="summary_large_image"/>
<link rel="icon" href="/favicon.ico?..." sizes="48x48" type="image/x-icon"/>
<link rel="icon" href="/icon.svg?..." sizes="any" type="image/svg+xml"/>
<link rel="apple-touch-icon" href="/apple-icon.png?..." sizes="180x180" type="image/png"/>
```

`robots.txt` allows `/`, disallows the console and onboarding routes and points to `/sitemap.xml`, which lists `/` and `/login`.
