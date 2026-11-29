import Link from "next/link";
import { PRIMARY_BUTTON_CLASS } from "@/components/console/styles";
import { formatRelative } from "@/lib/format";
import type { InboxItem } from "@/lib/types";

const NOTICE_NOTES: Record<string, string> = {
  flagged:
    "Este mensaje pedía algo que un asistente nunca debe hacer por su cuenta, así que no se pagó nada ni se agregó nada a tu calendario.",
  needs_password:
    "El banco protege este PDF con una clave. Agrégala una vez y se abrirán todos los estados de cuenta de este banco.",
};

const NOTICE_ACTIONS: Record<string, string> = {
  needs_password: "Agregar la clave",
};

const DEFAULT_ACTION = "Abrir";

export function NoticeThread({ item }: { item: InboxItem }) {
  const action = NOTICE_ACTIONS[item.status] ?? DEFAULT_ACTION;
  // A flagged mail links to its own thread, so it gets no button.
  const opensElsewhere =
    item.link !== null && item.link !== `/inbox?item=${item.id}`;
  return (
    <article className="flex flex-col gap-6">
      <h2 className="font-semibold text-inkstone text-xl leading-snug">
        {item.title}
      </h2>
      {item.subtitle && (
        <p className="text-[15px] text-slate leading-relaxed">
          {item.subtitle}
        </p>
      )}
      {NOTICE_NOTES[item.status] && (
        <p className="rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          {NOTICE_NOTES[item.status]}
        </p>
      )}
      {item.status === "flagged" && (
        <p className="text-smoke text-xs">Recibido {formatRelative(item.at)}</p>
      )}
      {opensElsewhere && item.link && (
        <Link href={item.link} className={`${PRIMARY_BUTTON_CLASS} self-start`}>
          {action}
        </Link>
      )}
    </article>
  );
}
