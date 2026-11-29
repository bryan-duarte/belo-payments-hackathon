import Link from "next/link";

const BACK_CLASS =
  "inline-flex min-h-9 w-fit items-center gap-1.5 rounded-full pr-3 text-sm font-medium text-slate transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet";

function BackArrow() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      className="size-4"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M13 8H3M7 4 3 8l4 4" />
    </svg>
  );
}

// One back affordance for every sub-view: a link when there is a route, a button when the view is local state.
export function BackButton({
  label,
  href,
  onClick,
}: {
  label: string;
  href?: string;
  onClick?: () => void;
}) {
  if (href) {
    return (
      <Link href={href} className={BACK_CLASS}>
        <BackArrow />
        {label}
      </Link>
    );
  }
  return (
    <button type="button" onClick={onClick} className={BACK_CLASS}>
      <BackArrow />
      {label}
    </button>
  );
}
