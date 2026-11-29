import { BackButton } from "@/components/console/BackButton";

// The header trail of a detail page: a Volver link to the parent and the current page's name.
export function BackTrail({
  parentHref,
  parentLabel,
  current,
}: {
  parentHref: string;
  parentLabel: string;
  current: string | null;
}) {
  return (
    <nav aria-label="Ruta" className="min-w-0">
      <ol className="flex min-w-0 items-center gap-2 text-sm">
        <li className="shrink-0">
          <BackButton href={parentHref} label={parentLabel} />
        </li>
        {current && (
          <>
            <li aria-hidden className="text-ash">
              /
            </li>
            <li
              aria-current="page"
              className="min-w-0 truncate font-medium text-inkstone"
            >
              {current}
            </li>
          </>
        )}
      </ol>
    </nav>
  );
}
