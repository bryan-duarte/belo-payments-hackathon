# Screenshot evidence: Belo account page (PR #9)

These were captured with Playwright (deviceScaleFactor 2) against the local backend and console (`pnpm build && pnpm start`), signed in as the demo user. The connected state uses a seeded connection row, because Cloudflare blocks real Belo from the cloud sandbox.

## Connected

The status tag, the permissions and Disconnect.

![Connected](01-connected.png)

## Not connected, after Disconnect

The explanation and the Connect Belo button.

![Disconnected](02-disconnected.png)

## Callback error and Belo unreachable

`?status=error&reason=access_denied` shows the plain cancellation message. Clicking Connect while Belo is unreachable shows the inline 502 error. That is what happens from the sandbox.

![Errors](03-callback-error-and-belo-unreachable.png)

## Mobile, 390 px

<img src="04-mobile.png" width="320" alt="Mobile">

## After merging main (Inbox, History, Memory, Webhooks)

The nav now has nine entries. On a phone they used to push the page to 617 px wide. The nav now scrolls on its own, so the page stays 390 px wide. All eight console pages were checked at 390 px.

![Desktop after merge](05-after-main-merge-desktop.png)

<img src="06-after-main-merge-mobile-nav-scrolled.png" width="320" alt="Mobile nav scrolled to Belo account">
