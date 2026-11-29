import { dayLabel } from "@/lib/calendarDates";
import type { Offer } from "@/lib/calendarTypes";

function validity(offer: Offer): string | null {
  if (offer.valid_on) return `Válida el ${dayLabel(offer.valid_on)}`;
  if (offer.valid_until)
    return `Válida hasta el ${dayLabel(offer.valid_until)}`;
  return null;
}

function sourceHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function FindingsList({ offers }: { offers: Offer[] }) {
  if (offers.length === 0) {
    return (
      <p className="text-slate text-sm">
        El agente no encontró ofertas con una fuente que pudiera verificar.
      </p>
    );
  }
  return (
    <ul className="flex flex-col gap-2">
      {offers.map((offer) => {
        const details = [
          offer.discount,
          offer.requires ? `Requiere ${offer.requires}` : null,
          validity(offer),
        ].filter(Boolean);
        return (
          <li
            key={`${offer.source_url}-${offer.title}`}
            className="flex flex-col gap-1 rounded-xl bg-cloud px-4 py-3"
          >
            <span className="font-medium text-inkstone text-sm">
              {offer.title}
            </span>
            {details.length > 0 && (
              <span className="text-slate text-xs">{details.join(" · ")}</span>
            )}
            <a
              href={offer.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="self-start rounded-sm text-slate text-xs underline decoration-ash underline-offset-4 transition-colors hover:text-inkstone hover:decoration-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
            >
              Fuente: {sourceHost(offer.source_url)}
            </a>
          </li>
        );
      })}
    </ul>
  );
}
