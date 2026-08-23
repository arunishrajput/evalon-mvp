"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

// Per-hackathon views (dashboard, rankings, submissions) live under
// `/admin/hackathons/[id]/*` — see the sub-nav rendered on those pages —
// since there's no global "all submissions" or "all rankings" view. This
// rail's one real destination is the hackathon index.
const ADMIN_LINKS = [{ href: "/admin/hackathons", label: "Hackathons" }];

/**
 * 200px left rail of label-styled links, signal left-border on the active
 * item — design system §7.
 */
export function AdminRail() {
  const pathname = usePathname();

  return (
    <nav className="w-[200px] shrink-0 border-r border-rule py-s4">
      <ul className="space-y-s1">
        {ADMIN_LINKS.map((link) => {
          const active = pathname === link.href;
          return (
            <li key={link.href}>
              <Link
                href={link.href}
                className={cn(
                  "block border-l-2 px-s4 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] transition-all duration-fast ease-evalon",
                  active
                    ? "border-signal bg-signal-wash text-txt-hi shadow-[inset_16px_0_28px_-24px_var(--signal-glow)]"
                    : "border-transparent text-txt-mid hover:translate-x-[2px] hover:border-rule-strong hover:text-txt-hi",
                )}
              >
                {link.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
