# Show the bank's password instructions from the statement emails

## Problem

Bryan (2026-11-29): in onboarding Gmail mode the agent asks "Clave del estado de cuenta de X"
with no help. Users rarely know the PDF password, but the bank's statement email says how it is
built. The agent must read those emails and show the bank's instructions next to the password
field. It must never guess or fill in the password.

## Audit (Bryan's Gmail, read-only, with his OK)

| Sender | Sentence in the email |
|---|---|
| `bci@eeccvirtual.cl` | "Para abrirlo debes ingresar tu clave que corresponde a tu RUT sin dígito verificador y si tu RUT es menor a 10 millones, debes anteponer un 0." |
| `cartoladigital@bancofalabella.cl` | "Para abrir tu Cartola ingresa tu RUT con dígito verificador, sin puntos ni guiones y si termina en K, debe ir en minúscula." |
| `estadodecuenta@cmr.cl` | "Para abrir este archivo, utiliza como clave tu RUT sin puntos y sin el dígito verificador." |

Why the existing hint reader showed nothing:

1. All three emails are HTML only (Gmail converts them to text on the fly). The reader sent the
   first 4,000 raw characters of the body to the model, which in an HTML email is mostly
   `<head>` and CSS, so the sentence never reached it.
2. Only the newest email of the bank was read. For Falabella that is either the cartola or the
   CMR email, and the two passwords differ.
3. The Falabella cartola sentence never says "clave", so a keyword search for "clave" alone
   misses it.

## Decisions (Bryan, 2026-11-29, decision cards)

- Read the real emails read-only to test: **yes**.
- Hints are stored **one per sender** inside a bank (Falabella cartola and CMR each get theirs).
- Extraction: **clean the text, send only the password passages to the model, and fall back to
  the bank's own sentence** when the model returns nothing.

## Changes

- `statements/password_hint.py`: `email_text` strips HTML (`<style>`, `<head>`, scripts) and
  entities; `password_passages` keeps the sentences that mention a password, or that say
  "abrir" plus RUT/dígito/etc., and drops "nunca te pediremos tu clave" warnings; the model gets
  only those passages (at most 1,500 chars, after the content guardrail); `fallback_rule` keeps
  the bank's sentence from "Para abrir..." on; `redact` hides any RUT or 4+ digit number in what
  is stored or shown. No password words, no model call.
- Prompt `password_hint`: quote the full instruction with its details; warnings are not the rule.
- `statements/service.discover`: groups the statement emails by sender and reads up to 3 of each
  sender's newest emails until one explains the password. Hints are saved per sender, and each
  found statement records its sender.
- DB (product, one migration `d6a5238af8a9`): new table `statement_password_hints`
  (owner, bank, sender, sender name, rule, format) and `statements.sender`.
- `StatementsService.password_hints(owner, bank)`: the hints of the senders whose PDFs are still
  locked (all hints when that is unknown, the old single hint for older data).
- Onboarding: `PasswordForm.hints` carries the list; the narrator draft points to them.
- Frontend: new `PasswordHints` block (quotes the bank, one entry per sender, format line) in
  the onboarding password card and under each locked bank on the Cartolas page.

## Verified

- Backend: `tests/test_statement_password_hints.py` (HTML fixtures shaped like the three real
  emails, name and RUT replaced) plus the statement and onboarding suites: 438 passed. The 7
  `test_audit.py` failures happen on main too in this cloud container (no pgaudit image).
- Frontend: `biome check` clean; screenshots in [EVIDENCE.md](EVIDENCE.md).
