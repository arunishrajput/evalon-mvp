import { cn } from "@/lib/utils";

/**
 * `label` type, amber, 1px amber border, chip radius. Sits inline with the
 * agent's score, never floating — design system §5.
 */
export function AgentAbstainedBadge({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-chip border border-warn px-s2 py-s1",
        "font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-warn",
        className,
      )}
    >
      Static analysis only
    </span>
  );
}
