import { cn } from "@/lib/utils";

export type EmptyStateTone = "graphite" | "warn" | "fail";

export interface EmptyStateProps {
  title: string;
  message: string;
  tone?: EmptyStateTone;
  action?: { label: string; onClick?: () => void; href?: string };
  className?: string;
}

const TONE_BORDER: Record<EmptyStateTone, string> = {
  graphite: "border-rule",
  warn: "border-warn-dim",
  fail: "border-fail",
};

const TONE_TITLE: Record<EmptyStateTone, string> = {
  graphite: "text-txt-lo",
  warn: "text-warn",
  fail: "text-fail",
};

/**
 * Never a bare "No data." Every empty/failure state names what happened and
 * offers the next action — design system §5, §6.
 */
export function EmptyState({ title, message, tone = "graphite", action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center gap-s2 rounded-card border bg-ink-50 px-s6 py-s8 text-center",
        TONE_BORDER[tone],
        className,
      )}
    >
      <span className={cn("font-data text-[11px] font-medium uppercase tracking-[0.14em]", TONE_TITLE[tone])}>
        {title}
      </span>
      <p className="max-w-[42ch] font-prose text-[15px] leading-[1.6] text-txt-mid">{message}</p>
      {action &&
        (action.href ? (
          <a href={action.href} className="font-prose text-[13px] text-signal hover:underline">
            {action.label}
          </a>
        ) : (
          <button type="button" onClick={action.onClick} className="font-prose text-[13px] text-signal hover:underline">
            {action.label}
          </button>
        ))}
    </div>
  );
}
