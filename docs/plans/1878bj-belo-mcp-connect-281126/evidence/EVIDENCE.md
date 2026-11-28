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
