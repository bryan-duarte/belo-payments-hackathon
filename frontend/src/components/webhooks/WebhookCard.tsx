"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import {
  DONE_TONE,
  errorMessage,
  NEUTRAL_TONE,
  ON_CARD_BUTTON_CLASS,
  PENDING_TONE,
  STOPPED_TONE,
  TAG_CLASS,
} from "@/components/webhooks/shared";
import { api } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import type {
  DeliveryStatus,
  Webhook,
  WebhookDelivery,
  WebhookWithSecret,
} from "@/lib/types";

const LOG_REFRESH_MS = 1500;
const LOG_REFRESH_ROUNDS = 4;
const SKELETON_ROWS = [0, 1];
const DELIVERY_TAGS: Record<DeliveryStatus, { label: string; tone: string }> = {
  succeeded: { label: "Entregado", tone: DONE_TONE },
  pending: { label: "Reintentando", tone: PENDING_TONE },
  failed: { label: "Falló", tone: STOPPED_TONE },
};

function deliveryTag(delivery: WebhookDelivery) {
  const isQueued = delivery.status === "pending" && delivery.attempts === 0;
  return isQueued
    ? { label: "En cola", tone: PENDING_TONE }
    : DELIVERY_TAGS[delivery.status];
}

function DeliveryLog({ deliveries }: { deliveries: WebhookDelivery[] }) {
  if (deliveries.length === 0) {
    return (
      <p className="text-slate text-sm">
        Aún no se ha enviado nada. Envía una prueba para ver aquí el primer
        envío.
      </p>
    );
  }
  return (
    <ul className="flex flex-col divide-y divide-mist">
      {deliveries.map((delivery) => {
        const tag = deliveryTag(delivery);
        return (
          <li key={delivery.id} className="flex flex-col gap-1 py-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className={`${TAG_CLASS} ${tag.tone}`}>{tag.label}</span>
              <code className="font-mono text-inkstone text-xs">
                {delivery.event_type}
              </code>
              <span className="text-smoke text-xs tabular-nums">
                {formatTimestamp(delivery.created_at)}
              </span>
              <span className="text-smoke text-xs">
                {delivery.attempts}{" "}
                {delivery.attempts === 1 ? "intento" : "intentos"}
                {delivery.response_status !== null &&
                  `, última respuesta ${delivery.response_status}`}
              </span>
            </div>
            <p className="text-inkstone">{delivery.summary}</p>
            {delivery.last_error && (
              <p className="break-all font-mono text-slate text-xs">
                {delivery.last_error}
              </p>
            )}
            {delivery.status === "pending" && delivery.next_attempt_at && (
              <p className="text-slate text-xs">
                Próximo intento {formatTimestamp(delivery.next_attempt_at)}
              </p>
            )}
          </li>
        );
      })}
    </ul>
  );
}

export function WebhookCard({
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
      setError(errorMessage(actionError, "No funcionó. Inténtalo de nuevo."));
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
          {webhook.description && (
            <h3 className="mr-1 font-display font-semibold text-base text-inkstone">
              {webhook.description}
            </h3>
          )}
          <span
            className={`${TAG_CLASS} ${webhook.active ? DONE_TONE : STOPPED_TONE}`}
          >
            {webhook.active ? "Activo" : "En pausa"}
          </span>
          <span className={`${TAG_CLASS} ${NEUTRAL_TONE} bg-porcelain`}>
            {webhook.format === "slack" ? "Slack" : "JSON"}
          </span>
        </div>
        <code className="break-all font-mono text-inkstone text-sm">
          {webhook.url}
        </code>
        <p className="text-slate text-sm">
          {webhook.event_types
            .map((eventType) => eventLabels.get(eventType) ?? eventType)
            .join(", ")}
        </p>
        <p className="text-smoke text-xs">
          Secreto <code className="font-mono">{webhook.secret_hint}</code>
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
          className={ON_CARD_BUTTON_CLASS}
        >
          {busyAction === "test" ? "Enviando..." : "Enviar prueba"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => setIsLogOpen((open) => !open)}
          aria-expanded={isLogOpen}
          className={ON_CARD_BUTTON_CLASS}
        >
          {isLogOpen ? "Ocultar envíos" : "Envíos"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={toggleActive}
          className={ON_CARD_BUTTON_CLASS}
        >
          {webhook.active ? "Pausar" : "Reanudar"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={rotateSecret}
          className={ON_CARD_BUTTON_CLASS}
        >
          Rotar secreto
        </button>
        {isConfirmingDelete ? (
          <>
            <button
              type="button"
              disabled={isBusy}
              onClick={remove}
              className={PRIMARY_BUTTON_CLASS}
            >
              Confirmar borrado
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => setIsConfirmingDelete(false)}
              className={ON_CARD_BUTTON_CLASS}
            >
              Conservarlo
            </button>
          </>
        ) : (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => setIsConfirmingDelete(true)}
            className={ON_CARD_BUTTON_CLASS}
          >
            Borrar
          </button>
        )}
      </div>
      {isLogOpen && (
        <section className="flex flex-col gap-2 border-mist border-t pt-4">
          <div className="flex items-center justify-between">
            <h4 className="font-medium text-inkstone text-sm">
              Envíos recientes
            </h4>
            <button
              type="button"
              onClick={() => loadDeliveries().catch(() => undefined)}
              className="min-h-10 px-2 text-slate text-sm hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet"
            >
              Actualizar
            </button>
          </div>
          {deliveries === null ? (
            <div className="flex flex-col gap-2" aria-busy="true">
              {SKELETON_ROWS.map((row) => (
                <div
                  key={row}
                  className="h-14 animate-pulse rounded-xl bg-mist"
                />
              ))}
            </div>
          ) : (
            <DeliveryLog deliveries={deliveries} />
          )}
        </section>
      )}
    </article>
  );
}
