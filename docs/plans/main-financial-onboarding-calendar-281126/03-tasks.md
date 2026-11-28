# Implementation Tasks

## Task Breakdown

### [Foundation: settings, crypto, Decisions gateway, content check](04-implementation/01-foundation/spec.md)
- [x] Add the dependencies
- [x] Add the settings groups
- [x] Document the keys
- [x] **Commit.** `build(backend): add composio and pypdf dependencies with settings groups` ← after steps 1-3
- [x] Move `TokenCipher`
- [x] **Commit.** `refactor(core): move the fernet token cipher to core` ← after step 4
- [x] Write the contracts
- [x] Write the service
- [x] Wire the client
- [x] **Commit.** `feat(decisions): add a typed openai decisions gateway` ← after steps 5-7
- [x] Add `check_content`
- [x] Add the domain event types
- [x] **Commit.** `feat(guardrails): check ingested content for injection and fraud` ← after steps 8-9

### [Gmail gateway (Composio)](04-implementation/02-gmail-gateway/spec.md)
- [x] Add the table
- [x] Add the repository
- [x] **Commit.** `feat(gmail): store composio gmail connections` ← after steps 1-2
- [x] Wrap the SDK
- [x] Write connect and confirm
- [x] Add the router and the bootstrap script
- [x] **Commit.** `feat(gmail): connect gmail through composio oauth` ← after steps 3-5
- [x] Write the payload parsers
- [x] Write `search`, `get_message` and `download_attachment`
- [x] Write `parse_webhook`
- [x] Write `mcp_session`
- [x] **Commit.** `feat(gmail): read messages and attachments for the backend` ← after steps 6-9

### [WhatsApp gateway (Kapso sandbox)](04-implementation/03-whatsapp-gateway/spec.md)
- [x] Add the table and the repository
- [x] Add the router
- [x] **Commit.** `feat(whatsapp): register a phone for the kapso sandbox` ← after steps 1-2
- [x] Port the Kapso helpers
- [x] Write `parse_webhook`
- [x] **Commit.** `feat(whatsapp): receive kapso document webhooks` ← after steps 3-4

### [Statement pipeline](04-implementation/04-statements/spec.md)
- [ ] Add the three tables
- [ ] Add the repository
- [ ] Add the bank catalog
- [ ] **Commit.** `feat(statements): store banks, statements and transactions` ← after steps 1-3
- [ ] Write `pdf_crypto`
- [ ] Write `FirecrawlParser`
- [ ] Write the extraction
- [ ] **Commit.** `feat(statements): decrypt and parse statement pdfs` ← after steps 4-6
- [ ] Write the discovery
- [ ] Write the password hint
- [ ] Write `ingest` and `submit_password`
- [ ] **Commit.** `feat(statements): discover statements in gmail and ask for passwords` ← after steps 7-9
- [ ] Add the upload path
- [ ] Add retry and the sweep
- [ ] Publish the event
- [ ] **Commit.** `feat(statements): upload, retry and restart recovery` ← after steps 10-12

### [Financial memory generator](04-implementation/05-financial-memory/spec.md)
- [ ] Add the agent DB tables
- [ ] Add the repository
- [ ] **Commit.** `feat(financial-memory): store facts, events and merchant profiles` ← after steps 1-2
- [ ] Port the L1 normalization
- [ ] Write the merchant classifier
- [ ] **Commit.** `feat(financial-memory): normalize and classify merchants with decisions` ← after steps 3-4
- [ ] Port the recurrence
- [ ] Port the traits
- [ ] Port income and anomalies
- [ ] **Commit.** `feat(financial-memory): detect recurrence, traits, income and anomalies` ← after steps 5-7
- [ ] Port the life events
- [ ] Score the salience
- [ ] **Commit.** `feat(financial-memory): detect life events and score salience` ← after steps 8-9
- [ ] Write the interpreters
- [ ] Port the reconciler
- [ ] Bridge to the memories
- [ ] **Commit.** `feat(financial-memory): write prose, reconcile and bridge to memories` ← after steps 10-12
- [ ] Write the service
- [ ] Write `profile`
- [ ] **Commit.** `feat(financial-memory): expose the profile and the generation run` ← after steps 13-14

### [Calendar: items, planner, API and dispatcher](04-implementation/06-calendar/spec.md)
- [ ] Add the table
- [ ] Add the repository
- [ ] **Commit.** `feat(calendar): store calendar items` ← after steps 1-2
- [ ] Write the rules
- [ ] Write the planner
- [ ] Write the research query
- [ ] **Commit.** `feat(calendar): plan items from the financial profile` ← after steps 3-5
- [ ] Write the projection
- [ ] Add the router
- [ ] **Commit.** `feat(calendar): expose the calendar window and item actions` ← after steps 6-7
- [ ] Write the claim
- [ ] Write the dispatcher
- [ ] Start the dispatcher
- [ ] **Commit.** `feat(calendar): dispatch due items as agent runs` ← after steps 8-10

### [Scheduled agents: research and Belo orders](04-implementation/07-agent-tasks/spec.md)
- [ ] Add the columns
- [ ] Add `start_task_run`
- [ ] Bind the launcher
- [ ] **Commit.** `feat(agent): give runs a purpose and a calendar link` ← after steps 1-3
- [ ] Change `stream_agent`
- [ ] Write `toolset_for`
- [ ] Add the limits per purpose
- [ ] **Commit.** `refactor(agent): build tools per run purpose` ← after steps 4-6
- [ ] Write `mcp_tools`
- [ ] Write `record_findings`
- [ ] Write the research prompt
- [ ] **Commit.** `feat(agent): research discounts with tavily and gmail mcp` ← after steps 7-9
- [ ] Write `get_bill` and `check_bill`
- [ ] Write `prepare_belo_order`
- [ ] Finish the runs
- [ ] **Commit.** `feat(agent): prepare belo payment orders for due bills` ← after steps 10-12

### [Bill intake: Gmail and WhatsApp webhooks](04-implementation/08-bill-intake/spec.md)
- [ ] Add the table
- [ ] Add the webhook router
- [ ] **Commit.** `feat(bill-intake): store inbound messages from signed webhooks` ← after steps 1-2
- [ ] Check the content
- [ ] Classify
- [ ] Route the statements
- [ ] **Commit.** `feat(bill-intake): classify and route each message` ← after steps 3-5
- [ ] Extract the bill
- [ ] Hold the suspicious bills
- [ ] Create the item
- [ ] Route WhatsApp documents
- [ ] **Commit.** `feat(bill-intake): turn bills into calendar items` ← after steps 6-9
- [ ] Add the notice kind
- [ ] **Commit.** `feat(inbox): show intake notices in the inbox` ← after step 10

### [Onboarding wizard (backend)](04-implementation/09-onboarding/spec.md)
- [ ] Add the tables
- [ ] Add the repository
- [ ] **Commit.** `feat(onboarding): store the wizard session and messages` ← after steps 1-2
- [ ] Write the narrator
- [ ] Write the step handlers
- [ ] Write `answer`
- [ ] **Commit.** `feat(onboarding): drive the wizard steps with narrated messages` ← after steps 3-5
- [ ] Publish each message
- [ ] Add the router
- [ ] Recover after a restart
- [ ] Finish the session
- [ ] **Commit.** `feat(onboarding): stream progress and recover from restarts` ← after steps 6-9

### [Advisor cleanup and merged transactions](04-implementation/10-advisor-and-accounts/spec.md)
- [ ] Skip the subscriptions
- [ ] Change the UI examples
- [ ] **Commit.** `fix(advisor): stop offering to pay subscriptions as bills` ← after steps 1-2
- [ ] Make the balance optional
- [ ] Merge the rows
- [ ] **Commit.** `feat(accounts): include statement transactions in the account history` ← after steps 3-4

### [Onboarding UI](04-implementation/11-onboarding-ui/spec.md)
- [ ] Add the API calls and the types
- [ ] Write `useOnboardingStream`
- [ ] Write the page and the screen
- [ ] **Commit.** `feat(onboarding-ui): add the onboarding route and message stream` ← after steps 1-3
- [ ] Write the Gmail card and the callback page
- [ ] Write the bank, password, upload, WhatsApp and retry cards
- [ ] Write the summary card
- [ ] **Commit.** `feat(onboarding-ui): render the wizard forms inline` ← after steps 4-6
- [ ] Gate the console
- [ ] **Commit.** `feat(console): send unfinished users to onboarding` ← after step 7

### [Calendar UI and run thread cards](04-implementation/12-calendar-ui/spec.md)
- [ ] Add the API calls and the types
- [ ] Write the date helpers
- [ ] Write the grid, the agenda and the chips
- [ ] Make it the home page
- [ ] **Commit.** `feat(calendar-ui): show the calendar board as the home page` ← after steps 1-4
- [ ] Write `ItemPanel`
- [ ] Write `BeloOrderCard`
- [ ] **Commit.** `feat(calendar-ui): open items, edit schedules and mark bills paid` ← after steps 5-6
- [ ] Map the new run events
- [ ] Route the notices
- [ ] **Commit.** `feat(inbox): render research findings and belo orders in run threads` ← after steps 7-8

## Task Order

```mermaid
flowchart LR
  M01[01 Foundation] --> M02[02 Gmail gateway]
  M01 --> M03[03 WhatsApp gateway]
  M02 --> M04[04 Statements]
  M04 --> M05[05 Financial memory]
  M04 --> M10[10 Advisor + accounts]
  M05 --> M06[06 Calendar]
  M06 --> M07[07 Scheduled agents]
  M02 --> M07
  M03 --> M08[08 Bill intake]
  M06 --> M08
  M06 --> M09[09 Onboarding wizard]
  M03 --> M09
  M09 --> M11[11 Onboarding UI]
  M07 --> M12[12 Calendar UI]
  M11 --> M12
```

> [!NOTE]
> Modules 03 and 10 are independent of the main chain. Run them in parallel with Modules 05 to 07.

### Post-Implementation Quality Gate
- [ ] Run a two-subagent quality pass over the recently-applied change:
  - [ ] **Bug sweep** — launch a subagent to search the modified code for possible bugs, issues, and inconsistencies (logic errors, edge cases, broken contracts, dead code, regressions). Report concrete findings as `file:line` references.
  - [ ] **Polish** — launch a subagent that improves code quality by invoking the `codebase-change` skill and applying the polish DIRECTLY to the changed files: delete unnecessary comments, make the code self-explanatory, give every variable an obvious purpose, maximize readability and maintainability, and remove unnecessary complexity. Resolve any real issues the bug sweep surfaced.
- [ ] **Commit the gate's changes.** `fix: {subject}` for bug fixes, `refactor: {subject}` for polish.
