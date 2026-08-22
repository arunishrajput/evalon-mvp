import { cn } from "@/lib/utils";

export interface DegradedBannerProps {
  /** Defaults to "Partial evaluation." per the §5 copy example. */
  title?: string;
  message: string;
  onLearnMore?: () => void;
  className?: string;
}

/**
 * Full-width, amber wash, 1px amber-dim border, no icon — the color is the
 * icon. Names the affected agents, explains the consequence, offers a next
 * step. Never apologizes — design system §5.
 */
export function DegradedBanner({ title = "Partial evaluation.", message, onLearnMore, className }: DegradedBannerProps) {
  return (
    <div
      role="status"
      className={cn("w-full rounded-card border border-warn-dim bg-warn-wash px-s4 py-s3", className)}
    >
      <p className="font-prose text-[15px] leading-[1.6] text-txt-hi">
        <span className="font-semibold">{title}</span> {message}
        {onLearnMore && (
          <>
            {" "}
            <button type="button" onClick={onLearnMore} className="text-signal hover:underline">
              What this means →
            </button>
          </>
        )}
      </p>
    </div>
  );
}
