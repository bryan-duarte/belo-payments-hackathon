"use client";

import { type FormEvent, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { RequestPreview } from "@/components/webhooks/RequestPreview";
import { errorMessage } from "@/components/webhooks/shared";
import { api } from "@/lib/api";
import type {
  DomainEventType,
  WebhookEventTypeInfo,
  WebhookWithSecret,
} from "@/lib/types";

const COLLAPSED_EVENT_COUNT = 8;
const LABEL_CLASS = "flex flex-col gap-1.5 text-sm font-medium text-inkstone";

function EventPicker({
  eventTypes,
  selected,
  onToggle,
}: {
  eventTypes: WebhookEventTypeInfo[];
  selected: Set<DomainEventType>;
  onToggle: (eventType: DomainEventType) => void;
}) {
  const [isExpanded, setIsExpanded] = useState(false);
  const canCollapse = eventTypes.length > COLLAPSED_EVENT_COUNT;
  const shown =
    isExpanded || !canCollapse
      ? eventTypes
      : eventTypes.filter(
          (eventType, index) =>
            index < COLLAPSED_EVENT_COUNT || selected.has(eventType.type),
        );
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 font-medium text-inkstone text-sm">
        Send me these events
      </legend>
      <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
        {shown.map((eventType) => (
          <label
            key={eventType.type}
            className="flex min-h-10 cursor-pointer items-start gap-3 py-2 text-inkstone text-sm leading-5"
          >
            <input
              type="checkbox"
              checked={selected.has(eventType.type)}
              onChange={() => onToggle(eventType.type)}
              className="mt-0.5 size-4 shrink-0 cursor-pointer accent-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
            />
            {eventType.label}
          </label>
        ))}
      </div>
      {canCollapse && (
        <button
          type="button"
          onClick={() => setIsExpanded((expanded) => !expanded)}
          className="mt-1 w-fit text-slate text-sm underline underline-offset-2 hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet"
        >
          {isExpanded
            ? "Show fewer events"
            : `Show all ${eventTypes.length} events`}
        </button>
      )}
    </fieldset>
  );
}

export function NewWebhookPanel({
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

  const previewEvent =
    eventTypes.find((eventType) => selected.has(eventType.type)) ?? null;

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <form
        onSubmit={handleSubmit}
        className={`${CARD_CLASS} flex flex-col gap-5`}
      >
        <h2 className={SECTION_HEADING_CLASS}>Add a webhook</h2>
        <div className="flex flex-col gap-1.5">
          <label className={LABEL_CLASS}>
            URL
            <input
              type="url"
              required
              placeholder="https://hooks.slack.com/services/..."
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              aria-describedby="webhook-url-hint"
              className={`${INPUT_CLASS} font-mono font-normal text-[13px]`}
            />
          </label>
          <p id="webhook-url-hint" className="text-[13px] text-slate">
            Slack incoming webhook URLs get Slack messages. Any other URL gets
            signed JSON.
          </p>
        </div>
        <label className={LABEL_CLASS}>
          Name (optional)
          <input
            maxLength={200}
            placeholder="Team alerts"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className={`${INPUT_CLASS} font-normal`}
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
        <div className="mt-auto flex items-center justify-between gap-3 pt-2">
          <span className="text-slate text-sm tabular-nums">
            {selected.size} {selected.size === 1 ? "event" : "events"}
          </span>
          <button
            type="submit"
            disabled={isSaving}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isSaving ? "Adding..." : "Add webhook"}
          </button>
        </div>
      </form>
      <RequestPreview url={url} eventType={previewEvent} />
    </div>
  );
}
