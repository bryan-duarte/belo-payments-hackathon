import { TypeIcon } from "@/components/calendar/EntryChip";
import {
  ENTRY_TYPE_FILL,
  ENTRY_TYPE_HINTS,
  ENTRY_TYPE_LABELS,
  type EntryType,
  FILTER_TYPES,
} from "@/components/calendar/entryTypes";

/** The legend doubles as a filter: each chip names a type and toggles it. */
export function TypeFilter({
  hiddenTypes,
  onToggle,
}: {
  hiddenTypes: ReadonlySet<EntryType>;
  onToggle: (type: EntryType) => void;
}) {
  return (
    <ul aria-label="Tipos de elemento" className="flex flex-wrap gap-1.5">
      {FILTER_TYPES.map((type) => {
        const isShown = !hiddenTypes.has(type);
        return (
          <li key={type}>
            <button
              type="button"
              aria-pressed={isShown}
              title={ENTRY_TYPE_HINTS[type]}
              onClick={() => onToggle(type)}
              className={`inline-flex min-h-8 items-center gap-1.5 rounded-full py-1 pr-3 pl-1.5 font-medium text-[13px] transition-opacity focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet ${
                isShown
                  ? type === "need"
                    ? "bg-violet-soft text-violet"
                    : `${ENTRY_TYPE_FILL[type]} text-inkstone`
                  : "bg-cloud text-smoke line-through"
              }`}
            >
              <TypeIcon type={type} size="sm" />
              {ENTRY_TYPE_LABELS[type]}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
