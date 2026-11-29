export function Switch({
  checked,
  onChange,
  label,
  disabled = false,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className="group inline-flex min-h-10 min-w-10 flex-none items-center justify-center rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40"
    >
      <span
        className={`relative h-[22px] w-[38px] rounded-full transition-colors ${checked ? "bg-inkstone" : "bg-ash"}`}
      >
        <span
          className={`absolute top-[3px] size-4 rounded-full bg-porcelain transition-[left] ${checked ? "left-[19px]" : "left-[3px]"}`}
        />
      </span>
    </button>
  );
}
