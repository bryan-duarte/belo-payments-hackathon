import {
  CARD_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_SUBHEADING_CLASS,
} from "@/components/console/styles";
import type { WebhookWithSecret } from "@/lib/types";

export function SecretNotice({
  webhook,
  onDismiss,
}: {
  webhook: WebhookWithSecret;
  onDismiss: () => void;
}) {
  return (
    <section
      className={`${CARD_CLASS} flex flex-col gap-3 border-violet`}
      aria-live="polite"
    >
      <h2 className="font-bold text-inkstone">Copy your signing secret now</h2>
      <p className={PAGE_SUBHEADING_CLASS}>
        It is shown only once. Every request carries an{" "}
        <code className="font-mono">X-Belo-Signature</code> header with{" "}
        <code className="font-mono">t=timestamp,v1=hmac</code>, the HMAC-SHA256
        of <code className="font-mono">timestamp.body</code> with this secret.
      </p>
      <code className="break-all rounded-[10px] bg-cloud px-3 py-2.5 font-mono text-inkstone text-sm">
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
