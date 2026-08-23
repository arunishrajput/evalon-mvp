import { cn } from "@/lib/utils";

export interface ReconnectingStripProps {
  className?: string;
}

/** SSE connection dropped and is auto-retrying, no user action needed.
 * `role="status"`/`aria-live="polite"` is baked in here rather than left to
 * each consumer, so a screen-reader user is never silently left unaware the
 * connection dropped (see `LiveDashboard.tsx`'s prior inline banner, which
 * had no live region at all). */
export function ReconnectingStrip({ className }: ReconnectingStripProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex items-center gap-s2 border-b border-warn-dim bg-warn-wash px-s3 py-s2",
        className,
      )}
    >
      <span className="h-[6px] w-[6px] shrink-0 animate-pulse rounded-full bg-warn" />
      <span className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-warn">
        Reconnecting…
      </span>
    </div>
  );
}
