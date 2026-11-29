import {
  CARD_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { ON_CARD_BUTTON_CLASS } from "@/components/webhooks/shared";
import type { WebhookWithSecret } from "@/lib/types";

export function SecretNotice({
  webhook,
  onDismiss,
}: {
  webhook: WebhookWithSecret;
  onDismiss: () => void;
}) {
  return (
    <section className={`${CARD_CLASS} flex flex-col gap-4`} aria-live="polite">
      <div className="flex max-w-[68ch] flex-col gap-1">
        <h2 className={SECTION_HEADING_CLASS}>
          Copia ahora tu secreto de firma
        </h2>
        <p className="text-slate text-sm">
          Se muestra solo una vez. Cada solicitud lleva un encabezado{" "}
          <code className="font-mono">X-Belo-Signature</code> con{" "}
          <code className="font-mono">t=timestamp,v1=hmac</code>, el HMAC-SHA256
          de <code className="font-mono">timestamp.body</code> con este secreto.
        </p>
      </div>
      <code className="break-all rounded-[10px] bg-porcelain px-3 py-2.5 font-mono text-inkstone text-sm">
        {webhook.secret}
      </code>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => navigator.clipboard?.writeText(webhook.secret)}
          className={PRIMARY_BUTTON_CLASS}
        >
          Copiar
        </button>
        <button
          type="button"
          onClick={onDismiss}
          className={ON_CARD_BUTTON_CLASS}
        >
          Listo
        </button>
      </div>
    </section>
  );
}
