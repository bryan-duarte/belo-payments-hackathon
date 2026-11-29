# Apply the picked designs to the frontend

## Overview

**Request**: Apply Bryan's picks from the [design options artifact](https://claude.ai/artifact/RcHZ2Dzt1d4csgBwFqM2SR) to the real frontend, remove the Runs section, and add professional abstract fintech imagery made with Cenini.

**Created**: 2026-11-29

**Picks**: Landing 1, Sign in 7, Frame and navigation 1, Onboarding 1, Calendar 5, Inbox 10, Approvals 3, Rules 7, Memory 6, History 2, Webhooks 4, Belo account 2.

## What

1. **Tokens.** `globals.css` moves to the root `DESIGN.md` system: Signal Violet `#594ff4` for action, Inkstone text, Cloud and Mist surfaces, Inter only (Source Serif goes). Old token names stay as aliases so nothing breaks while screens move.
2. **Console frame (pick 1).** Grouped side nav: Today (Calendar, Inbox, Approvals), Agents (History), Control (Rules, Memory), Settings (Webhooks, Belo account, Setup). Count badges for Inbox and Approvals, a Belo balance card, and a user row with sign out.
3. **Runs removed.** The `/runs` list and `/runs/[id]` pages, `RunDetailView`, `StepTimeline` and the nav item go. Run threads stay in the Inbox, which already shows steps, rules, the Belo order, steering and stop. Shared run components (`OperationCard`, `StatusTag`, `RuleResults`, `BeloOrderCard`, `FindingsList`) stay because Inbox, Approvals and Calendar use them.
4. **Landing (pick 1).** A new public page at `/` with the layered product cluster hero, features, how it works, trust (rules, approvals, tamper-proof history, Belo permissions), FAQ and dark footer. The `/` to `/calendar` redirect goes.
5. **Screens.** Each console screen and the sign-in page take the layout of its pick, using only data the API already returns. Mock content that has no API behind it is left out, not faked.
6. **Imagery.** Eight abstract images (frosted glass and porcelain forms, one violet accent, no text) in `frontend/public/images/`, used on the landing, sign in, onboarding, Belo connect and empty states. `DESIGN.md` gets an "Imagery" update that allows them.

## Why

Bryan picked one option per area to set the look of the product. The console must be easy to use first; the landing must look like a world-class fintech. Runs duplicated the Inbox run threads and the History.

## Impact

- Frontend only. No backend or migration changes.
- No new dependencies. Images are static `.webp` files served by Next.
- The product name stays a placeholder wordmark until the brand is chosen.
