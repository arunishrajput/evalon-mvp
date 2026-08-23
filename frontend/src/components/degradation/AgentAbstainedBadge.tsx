"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/utils";

/**
 * `label` type, amber, 1px amber border, chip radius. Sits inline with the
 * agent's score, never floating — design system §5. Amber is functional
 * (confidence-legend "fallback" color) — untouched; only the mount pop is new.
 */
export function AgentAbstainedBadge({ className }: { className?: string }) {
  return (
    <motion.span
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.2, ease: [0.2, 0.8, 0.2, 1] }}
      className={cn(
        "inline-flex items-center rounded-chip border-2 border-warn px-s3 py-s1",
        "font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-warn",
        className,
      )}
    >
      Static analysis only
    </motion.span>
  );
}
