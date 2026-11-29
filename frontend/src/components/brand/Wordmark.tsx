// Placeholder wordmark. The product has no name or logo yet; swap this one file when it does.
export const PRODUCT_NAME = "Product";

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-flex items-center gap-2 font-bold text-[17px] ${className}`}
    >
      <span
        aria-hidden
        className="inline-block size-[22px] rounded-[7px] border-2 border-current border-dashed opacity-70"
      />
      {PRODUCT_NAME}
    </span>
  );
}
