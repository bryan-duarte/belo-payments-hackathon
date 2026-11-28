import { dayLabel } from "@/lib/calendarDates";
import type { Offer } from "@/lib/calendarTypes";

function validity(offer: Offer): string | null {
  if (offer.valid_on) return `Valid on ${dayLabel(offer.valid_on)}`;
  if (offer.valid_until) return `Valid until ${dayLabel(offer.valid_until)}`;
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
      <p className="text-muted text-sm">
        The agent found no offer with a source it could check.
      </p>
    );
  }
  return (
    <ul className="flex flex-col gap-2">
      {offers.map((offer) => {
        const details = [
          offer.discount,
          offer.requires ? `Needs ${offer.requires}` : null,
          validity(offer),
        ].filter(Boolean);
        return (
          <li
            key={`${offer.source_url}-${offer.title}`}
            className="flex flex-col gap-1 rounded-lg border border-line px-4 py-3"
          >
            <span className="flex items-start gap-2 font-medium text-sm">
              <span aria-hidden>★</span>
              {offer.title}
            </span>
            {details.length > 0 && (
              <span className="text-muted text-xs">{details.join(" · ")}</span>
            )}
            <a
              href={offer.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="self-start text-xs underline transition-colors hover:text-belo focus-visible:outline-2 focus-visible:outline-ink"
            >
              Source: {sourceHost(offer.source_url)}
            </a>
          </li>
        );
      })}
    </ul>
  );
}
