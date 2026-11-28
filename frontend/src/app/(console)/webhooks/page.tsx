"use client";

import { type FormEvent, useCallback, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import type {
  DeliveryStatus,
  DomainEventType,
  Webhook,
  WebhookDelivery,
  WebhookEventTypeInfo,
  WebhookWithSecret,
} from "@/lib/types";

const LOG_REFRESH_MS = 1500;
const LOG_REFRESH_ROUNDS = 4;
const TAG_CLASS =
  "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium";
const DELIVERY_TAGS: Record<DeliveryStatus, { label: string; tone: string }> = {
  succeeded: { label: "Delivered", tone: "bg-ink text-white" },
  pending: { label: "Retrying", tone: "border border-ink text-ink" },
  failed: { label: "Failed", tone: "bg-sunken text-ink" },
};

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

function deliveryTag(delivery: WebhookDelivery) {
  const isQueued = delivery.status === "pending" && delivery.attempts === 0;
  return isQueued
    ? { label: "Queued", tone: "border border-ink text-ink" }
    : DELIVERY_TAGS[delivery.status];
}

function SecretNotice({
  webhook,
  onDismiss,
}: {
  webhook: WebhookWithSecret;
  onDismiss: () => void;
}) {
  return (
    <section className={`${CARD_CLASS} flex flex-col gap-3`} aria-live="polite">
      <h2 className="font-medium">Copy your signing secret now</h2>
      <p className="text-muted text-sm">
        It is shown only once. Every request carries an{" "}
        <code className="font-mono">X-Belo-Signature</code> header with{" "}
        <code className="font-mono">t=timestamp,v1=hmac</code>, the HMAC-SHA256
        of <code className="font-mono">timestamp.body</code> with this secret.
      </p>
      <code className="break-all rounded-lg bg-sunken px-3 py-2.5 font-mono text-sm">
        {webhook.secret}
      </code>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => navigator.clipboard?.writeText(webhook.secret)}
          className={GHOST_BUTTON_CLASS}
        >
          Copy
        </button>
        <button
          type="button"
          onClick={onDismiss}
          className={GHOST_BUTTON_CLASS}
        >
          Done
        </button>
      </div>
    </section>
  );
}

function EventPicker({
  eventTypes,
  selected,
  onToggle,
}: {
  eventTypes: WebhookEventTypeInfo[];
  selected: Set<DomainEventType>;
  onToggle: (eventType: DomainEventType) => void;
}) {
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm">Send me these events</legend>
      <div className="grid gap-1 sm:grid-cols-2">
        {eventTypes.map((eventType) => (
          <label
            key={eventType.type}
            className="flex min-h-10 items-center gap-3 text-sm"
          >
            <input
              type="checkbox"
              checked={selected.has(eventType.type)}
              onChange={() => onToggle(eventType.type)}
              className="size-4 accent-ink"
            />
            {eventType.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function NewWebhookForm({
  eventTypes,
  onCreated,
}: {
  eventTypes: WebhookEventTypeInfo[];
  onCreated: (webhook: WebhookWithSecret) => void;
}) {
  const [url, setUrl] = useState("");
  const [description, setDescription] = useState("");
  const [selected, setSelected] = useState<Set<DomainEventType>>(
    () => new Set(["operation.pending_approval", "operation.blocked"]),
  );
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  function toggle(eventType: DomainEventType) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(eventType)) next.delete(eventType);
      else next.add(eventType);
      return next;
    });
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selected.size === 0) {
      setError("Pick at least one event.");
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const created = await api.createWebhook({
        url: url.trim(),
        event_types: [...selected],
        description: description.trim() || null,
      });
      setUrl("");
      setDescription("");
      onCreated(created);
    } catch (createError) {
      setError(errorMessage(createError, "Could not add the webhook."));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className={`${CARD_CLASS} flex flex-col gap-4`}
    >
      <h2 className="font-medium">Add a webhook</h2>
      <label className="flex flex-col gap-1.5 text-sm">
        URL
        <input
          type="url"
          required
          placeholder="https://hooks.slack.com/services/..."
          value={url}
          onChange={(event) => setUrl(event.target.value)}
          className={`${INPUT_CLASS} font-mono`}
        />
      </label>
      <p className="text-muted text-sm">
        Slack incoming webhook URLs get Slack messages. Any other URL gets
        signed JSON.
      </p>
      <label className="flex flex-col gap-1.5 text-sm">
        Name (optional)
        <input
          maxLength={200}
          placeholder="Team alerts"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          className={INPUT_CLASS}
        />
      </label>
      <EventPicker
        eventTypes={eventTypes}
        selected={selected}
        onToggle={toggle}
      />
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className="flex justify-end">
        <button
          type="submit"
          disabled={isSaving}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSaving ? "Adding..." : "Add webhook"}
        </button>
      </div>
    </form>
  );
}

function DeliveryLog({ deliveries }: { deliveries: WebhookDelivery[] }) {
  if (deliveries.length === 0) {
    return <p className="text-muted text-sm">Nothing sent yet.</p>;
  }
  return (
    <ul className="flex flex-col divide-y divide-line">
      {deliveries.map((delivery) => {
        const tag = deliveryTag(delivery);
        return (
          <li key={delivery.id} className="flex flex-col gap-1 py-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`${TAG_CLASS} ${tag.tone}`}>{tag.label}</span>
              <code className="font-mono text-xs">{delivery.event_type}</code>
              <span className="text-muted text-xs">
                {formatTimestamp(delivery.created_at)}
              </span>
              <span className="text-muted text-xs">
                {delivery.attempts}{" "}
                {delivery.attempts === 1 ? "attempt" : "attempts"}
                {delivery.response_status !== null &&
                  `, last response ${delivery.response_status}`}
              </span>
            </div>
            <p>{delivery.summary}</p>
            {delivery.last_error && (
              <p className="break-all font-mono text-muted text-xs">
                {delivery.last_error}
              </p>
            )}
            {delivery.status === "pending" && delivery.next_attempt_at && (
              <p className="text-muted text-xs">
                Next try {formatTimestamp(delivery.next_attempt_at)}
              </p>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function WebhookCard({
  webhook,
  eventLabels,
  onChanged,
  onDeleted,
  onSecret,
}: {
  webhook: Webhook;
  eventLabels: Map<string, string>;
  onChanged: (webhook: Webhook) => void;
  onDeleted: (webhookId: string) => void;
  onSecret: (webhook: WebhookWithSecret) => void;
}) {
  const [deliveries, setDeliveries] = useState<WebhookDelivery[] | null>(null);
  const [isLogOpen, setIsLogOpen] = useState(false);
  const [isConfirmingDelete, setIsConfirmingDelete] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDeliveries = useCallback(async () => {
    setDeliveries(await api.webhookDeliveries(webhook.id));
  }, [webhook.id]);

  useEffect(() => {
    if (isLogOpen) loadDeliveries().catch(() => setDeliveries([]));
  }, [isLogOpen, loadDeliveries]);

  async function run(action: string, work: () => Promise<void>) {
    setBusyAction(action);
    setError(null);
    try {
      await work();
    } catch (actionError) {
      setError(errorMessage(actionError, "That did not work. Try again."));
    } finally {
      setBusyAction(null);
    }
  }

  async function refreshLogForAWhile() {
    for (let round = 0; round < LOG_REFRESH_ROUNDS; round += 1) {
      await new Promise((resolve) => setTimeout(resolve, LOG_REFRESH_MS));
      await loadDeliveries();
    }
  }

  const sendTest = () =>
    run("test", async () => {
      await api.testWebhook(webhook.id);
      setIsLogOpen(true);
      await loadDeliveries();
      refreshLogForAWhile().catch(() => undefined);
    });

  const toggleActive = () =>
    run("active", async () => {
      onChanged(
        await api.updateWebhook(webhook.id, { active: !webhook.active }),
      );
    });

  const rotateSecret = () =>
    run("rotate", async () => {
      const rotated = await api.rotateWebhookSecret(webhook.id);
      onChanged(rotated);
      onSecret(rotated);
    });

  const remove = () =>
    run("delete", async () => {
      await api.deleteWebhook(webhook.id);
      onDeleted(webhook.id);
    });

  const isBusy = busyAction !== null;

  return (
    <article className={`${CARD_CLASS} flex flex-col gap-4`}>
      <div className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`${TAG_CLASS} border border-ink text-ink`}>
            {webhook.format === "slack" ? "Slack" : "JSON"}
          </span>
          <span
            className={`${TAG_CLASS} ${webhook.active ? "bg-ink text-white" : "bg-sunken text-ink"}`}
          >
            {webhook.active ? "Active" : "Paused"}
          </span>
          {webhook.description && (
            <span className="font-medium">{webhook.description}</span>
          )}
        </div>
        <code className="break-all font-mono text-sm">{webhook.url}</code>
        <p className="text-muted text-sm">
          {webhook.event_types
            .map((eventType) => eventLabels.get(eventType) ?? eventType)
            .join(", ")}
        </p>
        <p className="text-muted text-xs">
          Secret <code className="font-mono">{webhook.secret_hint}</code>
        </p>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={isBusy || !webhook.active}
          onClick={sendTest}
          className={PRIMARY_BUTTON_CLASS}
        >
          {busyAction === "test" ? "Sending..." : "Send test"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => setIsLogOpen((open) => !open)}
          aria-expanded={isLogOpen}
          className={GHOST_BUTTON_CLASS}
        >
          {isLogOpen ? "Hide deliveries" : "Deliveries"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={toggleActive}
          className={GHOST_BUTTON_CLASS}
        >
          {webhook.active ? "Pause" : "Resume"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={rotateSecret}
          className={GHOST_BUTTON_CLASS}
        >
          Rotate secret
        </button>
        {isConfirmingDelete ? (
          <>
            <button
              type="button"
              disabled={isBusy}
              onClick={remove}
              className={PRIMARY_BUTTON_CLASS}
            >
              Confirm delete
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => setIsConfirmingDelete(false)}
              className={GHOST_BUTTON_CLASS}
            >
              Keep it
            </button>
          </>
        ) : (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => setIsConfirmingDelete(true)}
            className={GHOST_BUTTON_CLASS}
          >
            Delete
          </button>
        )}
      </div>
      {isLogOpen && (
        <section className="flex flex-col gap-2 border-line border-t pt-4">
          <div className="flex items-center justify-between">
            <h3 className="font-medium text-sm">Recent deliveries</h3>
            <button
              type="button"
              onClick={() => loadDeliveries().catch(() => undefined)}
              className="text-muted text-sm hover:text-belo"
            >
              Refresh
            </button>
          </div>
          {deliveries === null ? (
            <div
              className="h-16 animate-pulse rounded-lg bg-sunken"
              aria-busy="true"
            />
          ) : (
            <DeliveryLog deliveries={deliveries} />
          )}
        </section>
      )}
    </article>
  );
}

export default function WebhooksPage() {
  const [eventTypes, setEventTypes] = useState<WebhookEventTypeInfo[] | null>(
    null,
  );
  const [webhooks, setWebhooks] = useState<Webhook[]>([]);
  const [newSecret, setNewSecret] = useState<WebhookWithSecret | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.webhookEventTypes(), api.webhooks()])
      .then(([types, existing]) => {
        setEventTypes(types);
        setWebhooks(existing);
      })
      .catch(() => setError("Could not load your webhooks."));
  }, []);

  const eventLabels = new Map(
    (eventTypes ?? []).map((eventType) => [eventType.type, eventType.label]),
  );

  function replace(changed: Webhook) {
    setWebhooks((current) =>
      current.map((webhook) => (webhook.id === changed.id ? changed : webhook)),
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className={PAGE_HEADING_CLASS}>Webhooks</h1>
        <p className="text-muted text-sm">
          Get alerts in Slack or any system when the agent acts. Failed
          deliveries are retried 3 times with backoff.
        </p>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      {newSecret && (
        <SecretNotice
          webhook={newSecret}
          onDismiss={() => setNewSecret(null)}
        />
      )}
      {eventTypes === null ? (
        !error && (
          <div
            className="h-64 animate-pulse rounded-lg bg-sunken"
            aria-busy="true"
          />
        )
      ) : (
        <>
          {webhooks.map((webhook) => (
            <WebhookCard
              key={webhook.id}
              webhook={webhook}
              eventLabels={eventLabels}
              onChanged={replace}
              onDeleted={(webhookId) =>
                setWebhooks((current) =>
                  current.filter((existing) => existing.id !== webhookId),
                )
              }
              onSecret={setNewSecret}
            />
          ))}
          <NewWebhookForm
            eventTypes={eventTypes}
            onCreated={(created) => {
              setWebhooks((current) => [...current, created]);
              setNewSecret(created);
            }}
          />
        </>
      )}
    </div>
  );
}
