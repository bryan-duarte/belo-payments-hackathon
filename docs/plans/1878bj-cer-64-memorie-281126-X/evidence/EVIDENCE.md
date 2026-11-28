# CER-64 UI evidence

Captured on 2026-11-28 from the real console (`next build` + `next start`) against the local API and compose Postgres, logged in as the demo user. The data came from a real flow through the code: a run asked for approval for 80 USD to Netflix, the user approved it with a note, the memory pipeline stored a memory, and a later run recalled it. Luna and Claude were mocked because the session had no API keys.

## 1. Memory page

One memory learned from an approval and one added by hand.

![Memory page](01-memory-page.png)

## 2. Editing a memory inline

![Edit memory](02-edit-memory.png)

## 3. A turned-off memory, with the delete confirmation

![Turned off and delete confirm](03-turned-off-and-delete-confirm.png)

## 4. A run that recalled memories

The "Remembered what you told me" step lists the memories the agent used, and the agent summary cites one of them.

![Run recalls memory](04-run-recalls-memory.png)

## 5. Memory page at phone width (390 px)

![Memory page on a phone](05-memory-page-phone.png)
