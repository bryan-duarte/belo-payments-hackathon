"use client";

import { useState } from "react";
import type { WebhookEventTypeInfo } from "@/lib/types";

// Mirrors backend/modules/webhooks: formatting.py (body and Slack detection) and signing.py.
const SLACK_HOST = "hooks.slack.com";
const SLACK_PATH_PREFIX = "/services/";
const FALLBACK_PATH = "/tu/endpoint";

const EVENT_DATA_KEYS: Record<string, string[]> = {
  operation: [
    "operation_id",
    "run_id",
    "status",
    "counterparty",
    "amount",
    "currency",
    "account_id",
  ],
  run: ["run_id"],
  policy: ["policy_id", "version"],
};

const NODE_SNIPPET = `import crypto from "node:crypto";

// rawBody es el cuerpo de la solicitud tal como llegó, antes de JSON.parse.
export function verify(secret, header, rawBody) {
  const parts = Object.fromEntries(
    header.split(",").map((part) => part.split("=", 2)),
  );
  const expected = crypto
    .createHmac("sha256", secret)
    .update(\`\${parts.t}.\${rawBody}\`)
    .digest("hex");
  const received = parts.v1 ?? "";
  // Rechaza marcas de tiempo antiguas para evitar repeticiones.
  const isFresh = Math.abs(Date.now() / 1000 - Number(parts.t)) < 300;
  return (
    isFresh &&
    received.length === expected.length &&
    crypto.timingSafeEqual(Buffer.from(expected), Buffer.from(received))
  );
}`;

const PYTHON_SNIPPET = `import hashlib
import hmac
import time


# raw_body es el cuerpo de la solicitud tal como llegó, antes de json.loads.
def verify(secret: str, header: str, raw_body: bytes) -> bool:
    parts = dict(part.split("=", 1) for part in header.split(",") if "=" in part)
    timestamp = parts.get("t", "")
    if not timestamp.isdigit():
        return False
    signed = f"{timestamp}.".encode() + raw_body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    # Rechaza marcas de tiempo antiguas para evitar repeticiones.
    is_fresh = abs(time.time() - int(timestamp)) < 300
    return is_fresh and hmac.compare_digest(expected, parts.get("v1", ""))`;

type Tab = "request" | "node" | "python";

const TABS: { id: Tab; label: string }[] = [
  { id: "request", label: "Solicitud" },
  { id: "node", label: "Verificar en Node" },
  { id: "python", label: "Verificar en Python" },
];

const CODE_CLASS =
  "overflow-x-auto whitespace-pre font-mono text-[12px] text-mist leading-[1.65]";
const CAPTION_CLASS = "text-smoke text-xs uppercase tracking-[0.075em]";
const BLOCK_CLASS = "flex flex-col gap-2";

function parseTarget(url: string) {
  try {
    const parsed = new URL(url.trim());
    return {
      host: parsed.host,
      path: `${parsed.pathname}${parsed.search}`,
      isSlack:
        parsed.host === SLACK_HOST &&
        parsed.pathname.startsWith(SLACK_PATH_PREFIX),
    };
  } catch {
    return { host: null, path: FALLBACK_PATH, isSlack: false };
  }
}

function dataLines(eventType: string | null): string {
  const keys = eventType ? EVENT_DATA_KEYS[eventType.split(".")[0]] : null;
  if (!keys) return `  "data": { "...": "<campos de este evento>" }`;
  const fields = keys.map((key) => `    "${key}": "<${key}>"`).join(",\n");
  return `  "data": {\n${fields}\n  }`;
}

function genericBody(eventType: string | null): string {
  return [
    "{",
    `  "delivery_id": "<uuid>",`,
    `  "event_id": "<uuid>",`,
    `  "type": "${eventType ?? "<elige un evento>"}",`,
    `  "occurred_at": "<hora ISO 8601>",`,
    `  "owner_id": "<uuid>",`,
    `  "subject_id": "<uuid o null>",`,
    `  "summary": "<qué pasó, en una frase>",`,
    `${dataLines(eventType)}`,
    "}",
  ].join("\n");
}

function slackBody(label: string): string {
  return [
    "{",
    `  "text": "${label}: <qué pasó>",`,
    `  "blocks": [`,
    `    { "type": "header", "text": "${label}" },`,
    `    { "type": "section", "text": "<qué pasó>" },`,
    `    { "type": "context", "text": "<tipo de evento> a las <hora>" }`,
    "  ]",
    "}",
  ].join("\n");
}

export function RequestPreview({
  url,
  eventType,
}: {
  url: string;
  eventType: WebhookEventTypeInfo | null;
}) {
  const [tab, setTab] = useState<Tab>("request");
  const target = parseTarget(url);
  const type = eventType?.type ?? null;
  const headers = [
    `POST ${target.path}`,
    ...(target.host ? [`Host: ${target.host}`] : []),
    "Content-Type: application/json",
    `X-Belo-Event: ${type ?? "<tipo de evento>"}`,
    "X-Belo-Signature: t=<segundos unix>,v1=<digest hex>",
  ].join("\n");

  return (
    <section
      aria-label="Vista previa de la solicitud que enviamos"
      className="flex min-w-0 flex-col gap-5 overflow-hidden rounded-2xl bg-inkstone p-6"
    >
      <div role="tablist" className="-mx-3 -my-1 flex flex-wrap gap-1">
        {TABS.map((option) => (
          <button
            key={option.id}
            type="button"
            role="tab"
            id={`preview-tab-${option.id}`}
            aria-selected={tab === option.id}
            aria-controls="preview-panel"
            onClick={() => setTab(option.id)}
            className="inline-flex min-h-8 items-center rounded-full px-3 text-ash text-xs transition-colors hover:text-white focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet aria-selected:bg-graphite aria-selected:text-white"
          >
            {option.label}
          </button>
        ))}
      </div>
      <div
        id="preview-panel"
        role="tabpanel"
        aria-labelledby={`preview-tab-${tab}`}
        className="flex flex-col gap-6"
      >
        {tab === "request" && (
          <>
            <div className={BLOCK_CLASS}>
              <p className={CAPTION_CLASS}>Encabezados</p>
              <pre className={CODE_CLASS}>{headers}</pre>
            </div>
            <div className={BLOCK_CLASS}>
              <p className={CAPTION_CLASS}>Cuerpo</p>
              {target.isSlack && (
                <p className="text-ash text-xs">
                  Las URL de Slack reciben este mensaje de Slack en vez del
                  evento JSON.
                </p>
              )}
              <pre className={CODE_CLASS}>
                {target.isSlack
                  ? slackBody(eventType?.label ?? "<nombre del evento>")
                  : genericBody(type)}
              </pre>
            </div>
            <div className={BLOCK_CLASS}>
              <p className={CAPTION_CLASS}>Firma</p>
              <pre className={CODE_CLASS}>
                v1 = HMAC-SHA256(secreto, t + "." + cuerpo sin procesar)
              </pre>
            </div>
          </>
        )}
        {tab === "node" && <pre className={CODE_CLASS}>{NODE_SNIPPET}</pre>}
        {tab === "python" && <pre className={CODE_CLASS}>{PYTHON_SNIPPET}</pre>}
      </div>
    </section>
  );
}
