# Belo Agent: Monorepo Base Structure (CER-60)

> "Teaching a robot to spend your money is easy. Teaching it to ask first is the actual product."
> - El Barto

## Overview

**Request**: Create the base structure of a new monorepo for the Belo agentic-banking hackathon. Copy the modular-monolith layers of `bryan-duarte/blinka-hackathon`: the agent, the tools, the guardrails, the rules engine and the API. Then adapt them to a Belo payment agent.

**Created**: 2026-11-27

**Linear**: CER-60 · branch `1878bj/cer-60-basic`

## What

This plan creates a pnpm + turbo monorepo in `belo-payments-hackathon` with two apps:

- `backend/`: a FastAPI modular monolith (Python 3.13, uv). It has the same layers as the reference: `api → clients → modules`, plus `contracts` and `core`.
- `frontend/`: a Next.js console shell. It has login, runs, approvals and rules pages.

The skeleton ends with one end-to-end hello-world flow called "pay within budget or ask":

1. The user sends an instruction, for example "Pay 40 USD to Netflix".
2. The guardrails (OpenAI Decisions API, model `gpt-6-luna`) check the text.
3. A Claude deep agent (deepagents + LangGraph, Anthropic API) reads the simulated balances and requests the payment through a tool.
4. A deterministic rules engine gives one of three verdicts: `EXECUTE`, `REVIEW` or `BLOCK`.
5. A `REVIEW` waits for a human approval in the console.
6. Every decision goes into an append-only ledger with a plain-language explanation.

## Why

The challenge has three must-haves: clear rules, human control and transparency. The reference repo already solves all three for invoices.

This stage copies that platform once and makes the layer rules enforceable. Later issues then add only Belo-specific features. Examples are yields, FX, the real Belo MCP and WhatsApp.

## Impact

- The repo starts empty. All files are `NEW`.
- The plan has 6 modules: bootstrap, backend foundation, platform modules, Belo domain, agent core and console shell.
- The reference has 19 backend modules. This plan drops the 10 modules that are specific to accounts payable (AP), such as `invoice_ingestor`, `bills`, `inbox` and `whatsapp_gateway`.
- It keeps the platform pattern and adds `belo_gateway`, `accounts`, `cards` and `policy`.

## Flow

```mermaid
flowchart LR
  UI[Console] -->|POST /agent/runs| API
  API --> G{Guardrails<br/>gpt-6-luna}
  G -->|blocked| UI
  G -->|allowed| R[Agent runner]
  R --> A[Claude deep agent]
  A -->|list_accounts / get_rules| T[Tools]
  A -->|request_payment| P[policy.decide]
  P -->|EXECUTE| B[belo_gateway<br/>simulated bank]
  P -->|REVIEW| Q[Pending approval]
  Q -->|human approves| P
  P -->|BLOCK| L
  B --> L[(Decision ledger<br/>+ explanation)]
  R -.SSE events.-> UI
```

## Layer map

```text
backend/
├── api/          HTTP edge: routers, deps, error→status map      (may import clients, contracts, module errors)
├── container.py  composition root: the only place that builds services
├── clients/      one thin <Name>Client per module: the seam between modules
├── modules/      implementations: facade __init__.py + service/repository/models/errors
│   ├── platform: auth, llm_gateway, prompts, guardrails, memory (stub), realtime (SSE)
│   └── domain:   belo_gateway, accounts, cards, policy, payments, agent
├── contracts/    pydantic DTOs and StrEnums only
└── core/         config, logging, db pools, background registry
```

## Rule: native CLI first (mandatory)

> [!WARNING]
> Use the native CLI of a tool for every action that it supports. Do not write a generated file by hand when a CLI command creates it.

This rule applies to every module and every step. The CLI output gives versions, lockfiles and boilerplate that match the tool. Hand-written copies drift.

| Action | Use this command | Never do this |
|---|---|---|
| Create the git repo and branch | `git init -b 1878bj/cer-60-basic` | Create `.git/` by hand. |
| Create the root workspace | `pnpm init`, then `pnpm add -Dw turbo` | Write `package.json` dependencies by hand. |
| Create the Next.js app | `pnpm create next-app@latest frontend --ts --tailwind --eslint --app --src-dir --import-alias "@/*" --use-pnpm` | Copy the config files of the reference. |
| Add a frontend package | `pnpm --filter belo-agent-frontend add <pkg>` | Edit `dependencies` in `package.json`. |
| Create the Python project | `uv init --bare --python 3.13 backend` | Write the `[project]` table by hand. |
| Add a Python dependency | `uv add <pkg>` · `uv add --dev <pkg>` | Edit `dependencies` in `pyproject.toml`, or use `pip install`. |
| Lock and install | `uv lock` · `uv sync` | Edit `uv.lock`. |
| Run any Python tool | `uv run <tool>` (alembic, ruff, lint-imports, pytest, scripts) | Call the tool from a global or activated venv. |
| Create the Alembic setup | `uv run alembic init alembic`, then edit `alembic.ini` and `env.py` | Copy `alembic/` from the reference. |
| Create a migration | `uv run alembic -n <product\|agent> revision --autogenerate -m "<msg>"` | Write a file in `alembic/versions/` from nothing. |
| Create an empty migration (for example, the `vector` extension) | `uv run alembic -n agent revision -m "<msg>"`, then fill `upgrade` and `downgrade` | Copy a revision file and edit its ID. |
| Apply migrations | `uv run alembic -n <name> upgrade head` | Run DDL in `psql`. |
| Format and fix lint | `uv run ruff format` · `uv run ruff check --fix` · `pnpm lint` | Fix formatting by hand. |
| Start the local DBs | `docker compose up -d` | Run `docker run` with ad-hoc flags. |

Write a file by hand only when no CLI creates it. Examples are `turbo.json`, `pnpm-workspace.yaml`, `docker-compose.yml`, `.gitignore`, `.env.example`, the `[tool.*]` sections of `pyproject.toml` and the application code. After a CLI command, edit the generated file. Do not replace it.

## Watch out

> [!WARNING]
> Clone the reference repo before you implement: `gh repo clone bryan-duarte/blinka-hackathon /tmp/cer60-ref/blinka-hackathon`. Many steps say "port from the reference", and the specs give paths relative to that clone.

> [!WARNING]
> Keep money as `Decimal` in every layer. A `float` amount in a contract, a tool argument or a JSON response breaks the rules engine and the ledger.

> [!WARNING]
> Do not give the LLM a tool that moves money directly. Only `policy.decide` followed by `payments` can execute. This rule satisfies "no agents without limits or approval".
