"use client";

import { useEffect, useState } from "react";
import {
  ERROR_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { NewWebhookPanel } from "@/components/webhooks/NewWebhookPanel";
import { SecretNotice } from "@/components/webhooks/SecretNotice";
import { WebhookCard } from "@/components/webhooks/WebhookCard";
import { api } from "@/lib/api";
import type {
  Webhook,
  WebhookEventTypeInfo,
  WebhookWithSecret,
} from "@/lib/types";

function PanelSkeleton() {
  return (
    <div className="grid gap-6 lg:grid-cols-2" aria-busy="true">
      <div className="flex flex-col gap-5 rounded-2xl bg-cloud p-6">
        <div className="h-6 w-40 animate-pulse rounded bg-mist" />
        <div className="h-10 animate-pulse rounded-[10px] bg-mist" />
        <div className="h-10 animate-pulse rounded-[10px] bg-mist" />
        <div className="h-40 animate-pulse rounded-xl bg-mist" />
      </div>
      <div className="h-[560px] animate-pulse rounded-2xl bg-cloud" />
    </div>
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
      .catch(() => setError("No pudimos cargar tus webhooks."));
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
      <header className="flex flex-col gap-2">
        <h1 className={PAGE_HEADING_CLASS}>Webhooks</h1>
        <p className={`${PAGE_SUBHEADING_CLASS} max-w-[68ch]`}>
          Agrega un endpoint y revisa la solicitud exacta que enviamos y cómo
          verificarla. Los envíos fallidos se reintentan 3 veces, con espera
          creciente.
        </p>
      </header>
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
        !error && <PanelSkeleton />
      ) : (
        <>
          <NewWebhookPanel
            eventTypes={eventTypes}
            onCreated={(created) => {
              setWebhooks((current) => [...current, created]);
              setNewSecret(created);
            }}
          />
          {webhooks.length > 0 && (
            <section className="mt-2 flex flex-col gap-4">
              <h2 className={SECTION_HEADING_CLASS}>
                Tus webhooks{" "}
                <span className="font-medium text-smoke tabular-nums">
                  {webhooks.length}
                </span>
              </h2>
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
            </section>
          )}
        </>
      )}
    </div>
  );
}
