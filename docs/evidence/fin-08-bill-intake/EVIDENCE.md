# Module 08 Bill intake: UI evidence

Local run: backend on port 8008 with the branch migrations, frontend `next dev` on port 3008, demo user.
One flagged mail and one statement in `needs_password` were put in the test database to show the two notice kinds.

## Inbox with the two intake notices

Both notices count under "Needs you".

![Inbox with notices](01-inbox-notices.png)

## A held message

The content check blocked this mail, so the intake did not read it with a model and created no calendar item.

![Held message](02-held-message.png)

## A statement that needs its PDF password

The button opens `/onboarding?step=passwords`. That page comes with Module 11.

![Statement needs a password](03-statement-password.png)
