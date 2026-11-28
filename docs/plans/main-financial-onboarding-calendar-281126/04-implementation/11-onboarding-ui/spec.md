# Onboarding UI

| | |
|---|---|
| **What changes** | A new `/onboarding` page shows the wizard as a chat. Agent messages carry inline forms: connect Gmail, pick banks, type a PDF password with a hint, upload PDFs and register WhatsApp. |
| **Who notices** | A new user after the first login, and any user who runs the onboarding again. |
| **Files** | 14 new · 4 edited · 0 deleted |
| **Depends on** | [Onboarding wizard](../09-onboarding/spec.md), [Gmail gateway](../02-gmail-gateway/spec.md) |

## Today → Proposed

**Today.** After login the user lands on `/inbox`. No page connects mail or asks for banks.

**Proposed.** The console shell sends a user without a finished onboarding to `/onboarding`. That page lives outside `(console)` and checks the token itself. It streams the wizard messages and renders a card per form kind.

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `frontend/src/app/onboarding/page.tsx` | `NEW` | `~+25` | Token check, `<Suspense>`, `OnboardingScreen`. |
| `frontend/src/app/onboarding/gmail/callback/page.tsx` | `NEW` | `~+80` | Confirm the Composio account with retries, answer the Gmail form, return. |
| `frontend/src/components/onboarding/OnboardingScreen.tsx` | `NEW` | `~+120` | Header, message list, live region, the active form at the bottom. |
| `frontend/src/components/onboarding/OnboardingMessage.tsx` | `NEW` | `~+70` | Renders `text`, `progress`, `summary` and dispatches `form`. |
| `frontend/src/components/onboarding/forms/GmailConnectCard.tsx` | `NEW` | `~+45` | "Connect Gmail" button to the Composio URL. |
| `frontend/src/components/onboarding/forms/BankSelectCard.tsx` | `NEW` | `~+90` | Bank pills (multi-select), "Other bank" input, "Upload PDFs instead". |
| `frontend/src/components/onboarding/forms/PasswordCard.tsx` | `NEW` | `+70` | The hint, a password input, "Skip this bank". |
| `frontend/src/components/onboarding/forms/UploadCard.tsx` | `NEW` | `~+80` | Bank select and PDF file input. |
| `frontend/src/components/onboarding/forms/WhatsAppCard.tsx` | `NEW` | `~+60` | Phone input, sandbox number, "Skip". |
| `frontend/src/components/onboarding/forms/RetryCard.tsx` | `NEW` | `~+30` | One "Retry" button. |
| `frontend/src/components/onboarding/SummaryCard.tsx` | `NEW` | `~+80` | Facts list, calendar item counts, links to `/calendar` and `/memories`. |
| `frontend/src/lib/useOnboardingStream.ts` | `NEW` | `~+70` | SSE reader for `/onboarding/events`, dedup by `seq`, reconnect with backoff. |
| `frontend/src/lib/onboardingTypes.ts` | `NEW` | `~+80` | Mirrors `contracts/onboarding.py` and `contracts/gmail.py`. |
| `frontend/src/lib/api.ts` | `EDIT` | `~+40 −0` | Onboarding, Gmail, statement upload and WhatsApp calls. |
| `frontend/src/components/console/ConsoleShell.tsx` | `EDIT` | `~+12 −0` | Send an unfinished user to `/onboarding`. |
| `frontend/src/app/login/page.tsx` | `EDIT` | `~+1 −1` | `HOME_PATH` becomes `/calendar` (shared with [Calendar UI](../12-calendar-ui/spec.md)). |
| `frontend/src/lib/authGuard.ts` | `NEW` | `~+20` | `useRequireToken()` for pages outside the shell. |
| `frontend/src/components/console/styles.ts` | `EDIT` | `~+3 −0` | `PILL_TOGGLE_CLASS` for the bank pills. |

## What the user sees

```text
/onboarding
┌──────────────────────────────────────────────────────────┐
│ Belo  ·  Set up your financial profile         Step 5/8  │
├──────────────────────────────────────────────────────────┤
│ Belo agent                                               │
│ Encontré 6 estados de cuenta de BCI. Están protegidos.   │
│ El correo de BCI dice cómo es la clave.                  │
│ ┌──────────────────────────────────────────────────────┐ │
│ │ BCI statement password                               │ │
│ │ BCI says: "your RUT without the check digit"         │ │
│ │ Expected format: 8 digits                            │ │
│ │ [ ••••••••                    ]                      │ │
│ │ ( Unlock statements )   Skip this bank               │ │
│ └──────────────────────────────────────────────────────┘ │
│                                        You · Banks: BCI, │
│                                        Banco Falabella   │
│ ● Banco Falabella: 6 statements read, 412 transactions   │
└──────────────────────────────────────────────────────────┘
```

## Steps

### Unit 1 — `feat(onboarding-ui): add the onboarding route and message stream`

- [ ] **1. Add the API calls and the types.** Add `api.onboarding()`, `api.startOnboarding()`, `api.answerForm(formId, answer)`, `api.uploadStatements(bankSlug, files)`, `api.gmailConnect()`, `api.gmailConfirm(id)`.
    - *Done when* `pnpm check` passes.
- [ ] **2. Write `useOnboardingStream`.** Copy the fetch and `TextDecoderStream` pattern of `useRunStream`. Follow `/onboarding/events?since=` and dedup by `seq`.
    - *Done when* a new progress message appears without a reload.
- [ ] **3. Write the page and the screen.** `useRequireToken()` sends a signed-out user to `/login`. The screen calls `startOnboarding` once when the session has no messages. Render agent messages with the existing `Bubble` style and user echoes on the right.
    - *Done when* a new user sees the welcome message and the Gmail card.

### Unit 2 — `feat(onboarding-ui): render the wizard forms inline`

- [ ] **4. Write the Gmail card and the callback page.** The card calls `gmailConnect` and goes to `redirect_url`. The callback reads `connected_account_id`. It calls `gmailConfirm` up to 10 times, 1 s apart, while the status is `initiated`. It then answers the Gmail form and returns to `/onboarding`.
    - *Done when* a real Google consent returns to the wizard at the banks step.
- [ ] **5. Write the bank, password, upload, WhatsApp and retry cards.** Each card disables its button while it sends. Each card shows an inline `role="alert"` error. An answered form renders read-only.
    - *Done when* a wrong password shows the agent's "That password did not open the PDF" message and a new password card.
- [ ] **6. Write the summary card.** Show up to 8 facts, the calendar item counts by kind and two links.
    - *Done when* the final message links to `/calendar`.

> [!WARNING]
> Set `autoComplete="off"` and `type="password"` on the PDF password input. Clear the input state after a submit. Never put the value in the URL or in `console.log`.

### Unit 3 — `feat(console): send unfinished users to onboarding`

- [ ] **7. Gate the console.** After the token check in `ConsoleShell`, call `api.onboarding()` once. If the status is not `completed`, call `router.replace("/onboarding")`.
    - *Done when* a new user who opens `/calendar` lands on `/onboarding`, and a finished user stays.

## Changes

> [!NOTE]
> Snippets are orientative.

### `frontend/src/components/onboarding/forms/PasswordCard.tsx` (new)

```diff
--- /dev/null
+++ b/frontend/src/components/onboarding/forms/PasswordCard.tsx
@@ -0,0 +1,70 @@
+"use client";
+
+import { type FormEvent, useState } from "react";
+import {
+  CARD_CLASS,
+  ERROR_CLASS,
+  GHOST_BUTTON_CLASS,
+  INPUT_CLASS,
+  PRIMARY_BUTTON_CLASS,
+} from "@/components/console/styles";
+import { api } from "@/lib/api";
+import type { PasswordForm } from "@/lib/onboardingTypes";
+
+type Props = { formId: string; form: PasswordForm; answered: boolean };
+
+export function PasswordCard({ formId, form, answered }: Props) {
+  const [password, setPassword] = useState("");
+  const [isSending, setIsSending] = useState(false);
+  const [error, setError] = useState<string | null>(null);
+
+  async function send(answer: { password: string | null; skip: boolean }) {
+    setIsSending(true);
+    setError(null);
+    try {
+      await api.answerForm(formId, { kind: "password", ...answer });
+      setPassword("");
+    } catch {
+      setError("Could not send the password. Try again.");
+    } finally {
+      setIsSending(false);
+    }
+  }
+
+  function onSubmit(event: FormEvent) {
+    event.preventDefault();
+    if (password.trim()) void send({ password, skip: false });
+  }
+
+  if (answered) return null;
+
+  return (
+    <form onSubmit={onSubmit} className={`${CARD_CLASS} flex flex-col gap-3`}>
+      <h3 className="font-medium">{form.bank_name} statement password</h3>
+      {form.hint && <p className="text-sm text-muted">{form.bank_name} says: “{form.hint}”</p>}
+      {form.expected_format && (
+        <p className="text-sm text-muted">Expected format: {form.expected_format}</p>
+      )}
+      <input
+        type="password"
+        autoComplete="off"
+        aria-label={`${form.bank_name} PDF password`}
+        className={INPUT_CLASS}
+        value={password}
+        onChange={(event) => setPassword(event.target.value)}
+      />
+      {error && <p role="alert" className={ERROR_CLASS}>{error}</p>}
+      <div className="flex gap-2">
+        <button type="submit" className={PRIMARY_BUTTON_CLASS} disabled={isSending || !password}>
+          Unlock statements
+        </button>
+        {form.allow_skip && (
+          <button type="button" className={GHOST_BUTTON_CLASS} disabled={isSending}
+            onClick={() => void send({ password: null, skip: true })}>
+            Skip this bank
+          </button>
+        )}
+      </div>
+    </form>
+  );
+}
```

> [!DECISION]
> The bank email quote uses curly quotes, not a dash. `DESIGN.md` forbids em and en dashes in UI copy.

## Contracts

```ts
// lib/onboardingTypes.ts (mirror of contracts/onboarding.py)
export type OnboardingStep = "welcome" | "connect_gmail" | "banks" | "discover" | "passwords" | "analyze" | "plan" | "whatsapp" | "done";
export type FormSpec =
  | { kind: "gmail_connect" }
  | { kind: "bank_select"; options: string[]; allow_other: boolean; allow_upload: boolean }
  | PasswordForm
  | { kind: "upload"; bank_options: string[] }
  | { kind: "whatsapp_phone"; sandbox_number: string; optional: boolean }
  | { kind: "retry" };
export type PasswordForm = { kind: "password"; bank_slug: string; bank_name: string; hint: string | null; expected_format: string | null; allow_skip: boolean };
export type OnboardingMessage = { seq: number; role: "agent" | "user" | "system"; kind: "text" | "form" | "progress" | "summary";
  text: string | null; form_id: string | null; form: FormSpec | null; answered: boolean; data: Record<string, unknown> | null; created_at: string };
export type OnboardingView = { step: OnboardingStep; status: "in_progress" | "completed"; messages: OnboardingMessage[] };
```

## References

| Source | Path | Use it for |
|---|---|---|
| Blinka | `blinka-hackathon/frontend/src/app/inbox/callback/page.tsx` | The Composio callback with the confirm retry loop. Copy it. |
| Blinka | `blinka-hackathon/frontend/src/components/inbox/ConnectionBar.tsx` | The connect button, the redirect and the 409 "already connected" case. |
| Blinka | `blinka-hackathon/frontend/src/components/inbox/WhatsAppCard.tsx` | The phone registration card. |
| This repo | `frontend/src/components/approvals/PendingOperation.tsx` | The inline action card with busy state and inline error. |
| This repo | `frontend/src/components/inbox/ThreadEntries.tsx` (`Bubble`) and `frontend/src/lib/useRunStream.ts` | The bubble style and the SSE reader. |
| This repo | `frontend/DESIGN.md`, `frontend/AGENTS.md` | The tokens and the rules. Read the Next.js 16 docs in `node_modules/next/dist/docs/` first. |
