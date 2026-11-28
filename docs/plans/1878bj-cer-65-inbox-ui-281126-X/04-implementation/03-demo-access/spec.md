# Judges access: @nickname login

| | |
|---|---|
| **What changes** | Judges sign in with a nickname and get their own simulated bank. |
| **Who notices** | The judges. |
| **Files** | ~3 new · ~6 edited |
| **Depends on** | CER-60 `auth`, `belo_gateway` |

## Today → Proposed

**Today.** Only the seeded demo user can log in, with an email and a password.

**Proposed.**

- `GET /auth/config` → `{"open_signup": bool}`. Public.
- `POST /auth/nickname {"nickname": "ada_l"}` → `TokenResponse`. `404` when `BELO_DEMO__OPEN_SIGNUP` is false.
- The first login creates the user (`nickname`, email `ada_l@judges.belo.demo`, unusable random password) and calls `belo_gateway.open_demo_bank(user_id)`. Later logins with the same nickname reopen the same account. `open_demo_bank` is idempotent.
- `CurrentUser` gains `nickname: str | None`.

## Steps

- [ ] **1. Auth.** `ensure_nickname_user(nickname) -> (CurrentUser, created)`. *Done when* two concurrent calls return the same user.
- [ ] **2. Seed.** Move `DEMO_ACCOUNT_BALANCES` / `DEMO_CARD` into `modules/belo_gateway/demo_bank.py`. *Done when* the seed script and a nickname sign-up produce the same balances.
- [ ] **3. Module + routes.** `modules/demo_access` orchestrates auth + bank. *Done when* the route returns `404` with the flag off and a working token with it on.
