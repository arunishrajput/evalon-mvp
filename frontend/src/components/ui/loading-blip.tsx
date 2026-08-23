import { cn } from "@/lib/utils";

export interface LoadingBlipProps {
  label?: string;
  className?: string;
}

/**
 * Three out-of-phase, tri-color bouncing dots — the redesign's stand-in for
 * the old plain "Loading…" text. Covered by the global
 * `prefers-reduced-motion` override in `globals.css` like every other
 * infinite-loop animation, so it degrades to a static row of dots rather
 * than needing its own opt-out.
 */
export function LoadingBlip({ label = "Loading", className }: LoadingBlipProps) {
  return (
    <div className={cn("flex items-center gap-s2", className)}>
      <span className="flex items-center gap-1" aria-hidden="true">
        <span className="evalon-loading-dot h-[6px] w-[6px] rounded-full bg-pop" style={{ animationDelay: "0ms" }} />
        <span
          className="evalon-loading-dot h-[6px] w-[6px] rounded-full bg-signal"
          style={{ animationDelay: "150ms" }}
        />
        <span
          className="evalon-loading-dot h-[6px] w-[6px] rounded-full bg-pop2"
          style={{ animationDelay: "300ms" }}
        />
      </span>
      <span className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo">{label}…</span>
    </div>
  );
}
