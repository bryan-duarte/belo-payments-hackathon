# Scope the merchant classification cache per user

## Problem

`merchant_profiles` (agent DB) caches the Decisions classification of a merchant
key for every user. The key comes from statement text that the user controls
(for example a transfer description or a PDF they upload). The first user who
writes a row for a key fixes the classification for all users: `is_own_transfer`,
`is_merchant_spend`, `spend_category`, `life_domains` and `brand_display`. One user
can poison the profile, signals and facts of every other user.

## Decision (Bryan, 2026-11-28)

Per-user cache. Each owner has a separate cache row for each merchant key.
The trade-off: the same merchant is classified once per user, not once in total.

## Changes

1. `MerchantProfileRow`: add `owner_id`; the primary key becomes
   `(owner_id, merchant_key)`. The column name follows the module convention
   (`owner_id`, as in `financial_facts` and `financial_events`).
2. `FinancialMemoryRepository.merchant_profiles(owner_id, keys)` and
   `save_merchant_profiles(owner_id, profiles)`: filter and write by owner.
3. `FinancialMemoryService`: pass `owner_id` to both calls (`profile` and `_profiles`).
4. Agent migration on head `acd3d0ca73c8`: delete all cached rows, add `owner_id`,
   replace the primary key. Downgrade deletes the rows and restores the old key.
   > [!WARNING] Old rows have no owner and can already be poisoned, so the
   > migration deletes them. They are a cache: the next generation run
   > classifies the merchants again (one Decisions call per merchant per user).
5. Tests: the existing person test with an owner, plus a cross-user isolation
   test (owner A's profile is not visible to owner B, and B's save does not
   change A's row).

## Done when

- `alembic heads` shows one head for the agent DB.
- The full backend test suite passes on a fresh agent and product test DB.
