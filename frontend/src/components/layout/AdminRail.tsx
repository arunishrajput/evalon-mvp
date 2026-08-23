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
 * 200px left rail of pill nav links — active item gets the signature
 * pop-lime chip treatment.
 */
export function AdminRail() {
  const pathname = usePathname();

  return (
    <nav className="w-[200px] shrink-0 py-s5 pr-s3">
      <ul className="space-y-s1">
        {ADMIN_LINKS.map((link) => {
          const active = pathname === link.href;
          return (
            <li key={link.href}>
              <Link
                href={link.href}
                className={cn(
                  "block rounded-chip px-s4 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] transition-all duration-base ease-evalon",
                  active
                    ? "bg-pop text-txt-inv shadow-[3px_3px_0_0_var(--pop2-glow)]"
                    : "text-txt-mid hover:translate-x-[2px] hover:bg-ink-100 hover:text-txt-hi",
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
