import Link from "next/link";
import {
  CARD_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { dayLabel } from "@/lib/calendarDates";
import { formatMoney } from "@/lib/format";
import type { Currency } from "@/lib/types";

const MAX_FACTS = 8;

const KIND_LABELS: Record<string, string> = {
  research: "Investigación",
  bill: "Cuenta",
  card_statement: "Estado de cuenta",
  subscription: "Suscripción",
  offer: "Oferta",
};

const CADENCE_LABELS: Record<string, string> = {
  weekly: "semanal",
  biweekly: "quincenal",
  monthly: "mensual",
  quarterly: "trimestral",
  annual: "anual",
};

// Mirrors SPEND_CATEGORIES in backend/contracts/financial_memory.py.
const CATEGORY_LABELS: Record<string, string> = {
  groceries: "supermercado",
  fast_food: "comida rápida",
  restaurants: "restaurantes",
  coffee: "café",
  delivery: "delivery",
  health: "salud",
  pharmacy: "farmacia",
  fitness: "deporte",
  transport: "transporte",
  fuel: "combustible",
  streaming: "streaming",
  telecom: "telefonía e internet",
  utilities: "servicios básicos",
  housing: "vivienda",
  education: "educación",
  shopping: "compras",
  electronics: "tecnología",
  travel: "viajes",
  entertainment: "entretención",
  insurance: "seguros",
  financial: "servicios financieros",
  pets: "mascotas",
  other: "otros",
};

type Row = Record<string, unknown>;

function rows(value: unknown): Row[] {
  return Array.isArray(value)
    ? value.filter((row): row is Row => typeof row === "object" && row !== null)
    : [];
}

function names(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((name): name is string => typeof name === "string")
    : [];
}

function text(row: Row, key: string): string {
  const value = row[key];
  return typeof value === "string" ? value : "";
}

function profileFacts(data: Row): string[] {
  const facts: string[] = [];
  const banks = names(data.banks);
  if (banks.length > 0) facts.push(`Bancos: ${banks.join(", ")}`);
  const cards = names(data.cards);
  if (cards.length > 0) facts.push(`Tarjetas: ${cards.join(", ")}`);
  for (const subscription of rows(data.subscriptions)) {
    const money = formatMoney({
      amount: text(subscription, "amount"),
      currency: text(subscription, "currency") as Currency,
    });
    const cadence = CADENCE_LABELS[text(subscription, "cadence")] ?? "";
    facts.push(
      `Suscripción ${text(subscription, "name")}: ${money} ${cadence}`.trim(),
    );
  }
  for (const merchant of rows(data.top_merchants)) {
    const rawCategory = text(merchant, "category");
    const category = CATEGORY_LABELS[rawCategory] ?? rawCategory;
    facts.push(
      `Gastas seguido en ${text(merchant, "name")}${category ? ` (${category})` : ""}`,
    );
  }
  if (typeof data.salary_day === "number") {
    facts.push(`Día de sueldo: ${data.salary_day}`);
  }
  return facts.slice(0, MAX_FACTS);
}

function calendarFacts(data: Row): string[] {
  return rows(data.items).map((item) => {
    const kind = KIND_LABELS[text(item, "kind")] ?? text(item, "kind");
    const day = text(item, "on");
    return `${kind}: ${text(item, "title")}${day ? `, ${dayLabel(day)}` : ""}`;
  });
}

function links(data: Row): { label: string; href: string }[] {
  return rows(data.links)
    .map((link) => ({ label: text(link, "label"), href: text(link, "href") }))
    .filter((link) => link.href.startsWith("/"));
}

export function SummaryCard({ data }: { data: Row }) {
  const isPlan = typeof data.count === "number";
  const facts = isPlan ? calendarFacts(data) : profileFacts(data);
  const actions = links(data);
  if (facts.length === 0 && actions.length === 0 && !isPlan) return null;

  const actionRow = actions.length > 0 && (
    <div className="flex flex-wrap gap-2">
      {actions.map((link, index) => (
        <Link
          key={link.href}
          href={link.href}
          className={index === 0 ? PRIMARY_BUTTON_CLASS : GHOST_BUTTON_CLASS}
        >
          Ver {link.label.toLowerCase()}
        </Link>
      ))}
    </div>
  );
  if (facts.length === 0 && !isPlan) return actionRow;

  return (
    <div className="flex flex-col gap-4">
      <div className={`${CARD_CLASS} flex flex-col gap-4`}>
        {isPlan && (
          <p className="font-display font-semibold text-base text-inkstone">
            {String(data.count)} {data.count === 1 ? "evento" : "eventos"} en tu
            calendario
          </p>
        )}
        {facts.length > 0 && (
          <ul className="flex flex-col gap-2 text-inkstone text-sm leading-[1.5]">
            {facts.map((fact) => (
              <li key={fact} className="flex gap-2.5">
                <span
                  aria-hidden
                  className="mt-[9px] size-1 shrink-0 rounded-full bg-slate"
                />
                {fact}
              </li>
            ))}
          </ul>
        )}
      </div>
      {actionRow}
    </div>
  );
}
