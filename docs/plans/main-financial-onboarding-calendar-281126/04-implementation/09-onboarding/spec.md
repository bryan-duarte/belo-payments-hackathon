# Onboarding wizard (backend)

| | |
|---|---|
| **What changes** | A scripted step machine drives the onboarding chat. Each step posts a message that Claude narrates. Some messages carry a form. Long steps run in the background and stream progress. |
| **Who notices** | A new user, on `/onboarding` ([Onboarding UI](../11-onboarding-ui/spec.md)). |
| **Files** | 12 new · 4 edited · 0 deleted |
| **Depends on** | [Gmail gateway](../02-gmail-gateway/spec.md), [WhatsApp gateway](../03-whatsapp-gateway/spec.md), [Statement pipeline](../04-statements/spec.md), [Financial memory](../05-financial-memory/spec.md), [Calendar](../06-calendar/spec.md) |

## Today → Proposed

**Today.** A new user lands on an empty inbox. The agent knows nothing about the user.

**Proposed.** `OnboardingClient` keeps one session per user and an append-only message list. Code decides every step. Claude writes the words. The frontend renders `text`, `form`, `progress` and `summary` messages.

```mermaid
stateDiagram-v2
  [*] --> welcome
  welcome --> connect_gmail
  connect_gmail --> banks: gmail active
  banks --> discover: banks chosen
  banks --> discover: PDFs uploaded (second way)
  discover --> passwords: some PDFs locked
  discover --> analyze: no PDF locked
  passwords --> passwords: wrong password / next bank
  passwords --> analyze: all banks open or skipped
  analyze --> plan: facts written
  plan --> whatsapp: calendar planned
  whatsapp --> done: phone saved or skipped
  done --> [*]
```

## Files

| File | Change | +/− | What happens |
|---|---|---|---|
| `backend/contracts/onboarding.py` | `NEW` | `~+150` | Step, message, form spec and form answer DTOs. |
| `backend/modules/onboarding/models.py` | `NEW` | `~+35` | `OnboardingSessionRow`, `OnboardingMessageRow`. |
| `backend/modules/onboarding/repository.py` | `NEW` | `~+90` | Session upsert, step move, message append, form answer mark. |
| `backend/modules/onboarding/steps.py` | `NEW` | `+77` | The step handlers. |
| `backend/modules/onboarding/narrator.py` | `NEW` | `~+55` | Claude narration with a timeout and a template fallback. |
| `backend/modules/onboarding/templates.py` | `NEW` | `~+60` | The fallback text per step. |
| `backend/modules/onboarding/service.py` | `NEW` | `~+150` | `start`, `view`, `answer`, `upload`, `follow`, `retry`, `sweep_interrupted`. |
| `backend/modules/onboarding/errors.py` | `NEW` | `~+15` | `FormNotOpenError`, `OnboardingStepError`. |
| `backend/modules/prompts/onboarding_narrator.py` | `NEW` | `~+40` | The narrator prompt. |
| `backend/clients/onboarding.py` | `NEW` | `~+40` | `OnboardingClient` facade. |
| `backend/api/routers/onboarding.py` | `NEW` | `~+90` | The onboarding endpoints and the SSE stream. |
| `backend/alembic/versions/product/<rev>_onboarding.py` | `NEW` | `~+40` | Create the two tables. |
| `backend/alembic/env.py` | `EDIT` | `~+1 −0` | Add `modules.onboarding.models`. |
| `backend/api/routers/__init__.py` | `EDIT` | `~+2 −0` | Mount `onboarding_router`. |
| `backend/api/app.py` | `EDIT` | `~+4 −0` | Map the errors. Call `onboarding.sweep_interrupted()`. |
| `backend/container.py` | `EDIT` | `~+10 −0` | Build `OnboardingClient`. |

## Steps

### Unit 1 — `feat(onboarding): store the wizard session and messages`

- [ ] **1. Add the tables.** `onboarding_sessions`: `owner_id` (pk), `step`, `status`, `banks` (JSONB), `started_at`, `completed_at`, `updated_at`. `onboarding_messages`: `seq` (identity pk), `owner_id`, `role`, `kind`, `payload` (JSONB), `form_id`, `answered`, `created_at`.
    - *Done when* the migration creates both tables.
- [ ] **2. Add the repository.**
    - *Done when* `append_message` returns increasing `seq` values.

### Unit 2 — `feat(onboarding): drive the wizard steps with narrated messages`

- [ ] **3. Write the narrator.** `narrate(step, facts)` calls `llm.extract` with a 6 s timeout. On any error it returns the template text. The prompt asks for at most 3 short sentences in `onboarding.language` (default `es`), with no numbers that are not in `facts`.
    - *Done when* a narration with the LLM key removed still returns the template text.
- [ ] **4. Write the step handlers.** One handler per step. A handler appends messages, opens forms and moves the step. Long handlers (`discover`, `passwords` resume, `analyze`, `plan`) run through `registry.spawn` and post `progress` messages.
    - *Done when* `start` posts the welcome text and the Gmail form.
- [ ] **5. Write `answer`.** Validate that the form is open and of the right kind, mark it answered, append a `user` message with a safe echo (never the password), and run the next handler.
    - *Done when* a second answer to the same form returns 409.

> [!WARNING]
> Never store the password in `onboarding_messages`. Echo it as "Password sent for BCI". Pass the value only to `statements.submit_password` as a `SecretStr`.

### Unit 3 — `feat(onboarding): stream progress and recover from restarts`

- [ ] **6. Publish each message.** Publish each new message on the realtime channel `onboarding:{owner_id}`. `follow` replays the stored messages after `since_seq`, then follows the channel, with dedup by `seq`.
    - *Done when* two browser tabs show the same progress lines.
- [ ] **7. Add the router.**
    - `GET /onboarding`
    - `POST /onboarding/start`
    - `POST /onboarding/forms/{form_id}`
    - `POST /onboarding/uploads` (multipart: `bank_slug` and files)
    - `POST /onboarding/retry`
    - `GET /onboarding/events?since=`
    - *Done when* the SSE stream emits `event: onboarding_message` frames with a 15 s keep-alive.
- [ ] **8. Recover after a restart.** `sweep_interrupted` finds the sessions in a working step. It posts "The analysis stopped. Tap Retry." with a `retry` form.
    - *Done when* a restart during `analyze` shows the retry form after reload.
- [ ] **9. Finish the session.** At `done`, set `completed_at`, publish `ONBOARDING_COMPLETED`, and post a `summary` message with links to `/calendar` and `/memories`.
    - *Done when* `GET /onboarding` returns `status: "completed"`.

## Changes

> [!NOTE]
> Snippets are orientative.

### `backend/modules/onboarding/steps.py` (new)

```diff
--- /dev/null
+++ b/backend/modules/onboarding/steps.py
@@ -0,0 +1,77 @@
+from contracts.financial_memory import GenerationMode
+from contracts.onboarding import (
+    BankSelectForm,
+    GmailConnectForm,
+    OnboardingStep,
+    PasswordForm,
+    WhatsAppForm,
+)
+from contracts.statements import StatementStatus
+
+KNOWN_BANKS = ("Banco Falabella", "BCI", "Santander", "Banco de Chile", "BancoEstado", "Itaú", "Scotiabank")
+
+
+class StepHandlers:
+    """Each handler appends messages and returns the next step. Code decides; the narrator only words it."""
+
+    async def welcome(self, ctx: StepContext) -> OnboardingStep:
+        await ctx.say(OnboardingStep.WELCOME, {})
+        await ctx.ask(GmailConnectForm())
+        return OnboardingStep.CONNECT_GMAIL
+
+    async def gmail_connected(self, ctx: StepContext) -> OnboardingStep:
+        state = await ctx.gmail.status(ctx.owner_id)
+        await ctx.say(OnboardingStep.CONNECT_GMAIL, {"email": state.email_address})
+        await ctx.ask(BankSelectForm(options=list(KNOWN_BANKS), allow_other=True, allow_upload=True))
+        return OnboardingStep.BANKS
+
+    async def discover(self, ctx: StepContext) -> OnboardingStep:
+        found = []
+        for bank in ctx.session.banks:
+            emails = await ctx.statements.discover(ctx.owner_id, bank.slug, ctx.months)
+            await ctx.progress(f"{bank.display_name}: {len(emails)} statements found")
+            found.extend(await ctx.statements.register(ctx.owner_id, emails))
+        views = await ctx.statements.ingest(ctx.owner_id, [s.id for s in found], ctx.progress)
+        return await self._after_ingest(ctx, views)
+
+    async def password_given(self, ctx: StepContext, form: PasswordForm, password) -> OnboardingStep:
+        try:
+            views = await ctx.statements.submit_password(ctx.owner_id, form.bank_slug, password)
+        except WrongPdfPasswordError:
+            await ctx.say(OnboardingStep.PASSWORDS, {"bank": form.bank_name, "wrong": True})
+            await ctx.ask(form.reopen())
+            return OnboardingStep.PASSWORDS
+        return await self._after_ingest(ctx, views)
+
+    async def analyze(self, ctx: StepContext) -> OnboardingStep:
+        await ctx.progress("Reading your spending habits")
+        report = await ctx.memory.generate(ctx.owner_id, GenerationMode.BACKFILL)
+        profile = await ctx.memory.profile(ctx.owner_id)
+        await ctx.summary(OnboardingStep.ANALYZE, profile_facts(profile, report))
+        return await self.plan(ctx)
+
+    async def plan(self, ctx: StepContext) -> OnboardingStep:
+        items = await ctx.calendar.plan(ctx.owner_id)
+        await ctx.summary(OnboardingStep.PLAN, calendar_facts(items))
+        await ctx.ask(WhatsAppForm(sandbox_number=ctx.sandbox_number, optional=True))
+        return OnboardingStep.WHATSAPP
+
+    async def _after_ingest(self, ctx: StepContext, views) -> OnboardingStep:
+        locked = _first_locked_bank(views, ctx.session.skipped_banks)
+        if locked is None:
+            return await self.analyze(ctx)
+        hint = await ctx.statements.hint_for(ctx.owner_id, locked.slug)
+        await ctx.say(OnboardingStep.PASSWORDS, {"bank": locked.display_name, "hint": hint.rule})
+        await ctx.ask(PasswordForm(bank_slug=locked.slug, bank_name=locked.display_name,
+                                   hint=hint.rule, expected_format=hint.expected_format, allow_skip=True))
+        return OnboardingStep.PASSWORDS
+
+
+def _first_locked_bank(views, skipped: set[str]):
+    for view in views:
+        if view.status is StatementStatus.NEEDS_PASSWORD and view.bank_slug not in skipped:
+            return view.bank
+    return None
+
+
+__all__ = ["KNOWN_BANKS", "StepHandlers"]
```

> [!NOTE]
> `statements.hint_for` returns the stored hint of the latest statement email of that bank. Add it to the client of [Statement pipeline](../04-statements/spec.md#contracts).

## Contracts

```python
# contracts/onboarding.py
class OnboardingStep(StrEnum):
    WELCOME = "welcome"; CONNECT_GMAIL = "connect_gmail"; BANKS = "banks"; DISCOVER = "discover"
    PASSWORDS = "passwords"; ANALYZE = "analyze"; PLAN = "plan"; WHATSAPP = "whatsapp"; DONE = "done"

class OnboardingStatus(StrEnum): IN_PROGRESS = "in_progress"; COMPLETED = "completed"

class GmailConnectForm(StrictModel):  kind: Literal["gmail_connect"] = "gmail_connect"
class BankSelectForm(StrictModel):    kind: Literal["bank_select"] = "bank_select"; options: list[str]; allow_other: bool; allow_upload: bool
class PasswordForm(StrictModel):      kind: Literal["password"] = "password"; bank_slug: str; bank_name: str
                                      hint: str | None; expected_format: str | None; allow_skip: bool
class UploadForm(StrictModel):        kind: Literal["upload"] = "upload"; bank_options: list[str]
class WhatsAppForm(StrictModel):      kind: Literal["whatsapp_phone"] = "whatsapp_phone"; sandbox_number: str; optional: bool
class RetryForm(StrictModel):         kind: Literal["retry"] = "retry"
FormSpec = Annotated[GmailConnectForm | BankSelectForm | PasswordForm | UploadForm | WhatsAppForm | RetryForm, Field(discriminator="kind")]

class OnboardingMessage(ApiModel):
    seq: int; role: Literal["agent", "user", "system"]
    kind: Literal["text", "form", "progress", "summary"]
    text: str | None; form_id: UUID | None; form: FormSpec | None; answered: bool
    data: dict[str, object] | None          # summary payload: facts, items, links
    created_at: datetime

class OnboardingView(ApiModel):
    step: OnboardingStep; status: OnboardingStatus; messages: list[OnboardingMessage]

# POST /onboarding/forms/{form_id}
class GmailConnectAnswer(ApiModel):  kind: Literal["gmail_connect"]; connected: bool
class BankSelectAnswer(ApiModel):    kind: Literal["bank_select"]; banks: list[str] = Field(min_length=1, max_length=6)
class PasswordAnswer(ApiModel):      kind: Literal["password"]; password: SecretStr | None; skip: bool = False
class WhatsAppAnswer(ApiModel):      kind: Literal["whatsapp_phone"]; phone: str | None; skip: bool = False
class RetryAnswer(ApiModel):         kind: Literal["retry"]
FormAnswer = Annotated[GmailConnectAnswer | BankSelectAnswer | PasswordAnswer | WhatsAppAnswer | RetryAnswer, Field(discriminator="kind")]
```

## References

| Source | Path | Use it for |
|---|---|---|
| This repo | `backend/api/routers/agent.py` (`GET /agent/runs/{id}/events`) and `backend/modules/agent/events.py` | Replay, then follow with dedup by `seq`. Copy it for `GET /onboarding/events`. |
| This repo | `backend/api/routers/inbox.py` | The SSE keep-alive frame. |
| This repo | `backend/modules/agent/service.py` (`sweep_orphans`) | The restart sweep. |
| Blinka | `blinka-hackathon/backend/modules/inbox/notifier.py` | Short user-facing status lines per pipeline stage. |
| Vera | `vera_work/subsystem-memory-gen-ai/src/services/generation.py` (run modes) | `backfill` at onboarding and `daily` afterwards. |
