"use client";

import { motion } from "framer-motion";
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
 * step. Never apologizes — design system §5. Amber is functional here (the
 * confidence-legend "degraded" color), never decorative — only the entrance
 * is new, the palette is untouched.
 */
export function DegradedBanner({ title = "Partial evaluation.", message, onLearnMore, className }: DegradedBannerProps) {
  return (
    <motion.div
      role="status"
      initial={{ opacity: 0, y: -6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn("w-full rounded-card border-2 border-warn-dim bg-warn-wash px-s4 py-s3", className)}
    >
      <p className="font-prose text-[15px] leading-[1.6] text-txt-hi">
        <span className="font-semibold">{title}</span> {message}
        {onLearnMore && (
          <>
            {" "}
            <button type="button" onClick={onLearnMore} className="font-semibold text-pop-dim hover:underline">
              What this means →
            </button>
          </>
        )}
      </p>
    </motion.div>
  );
}
