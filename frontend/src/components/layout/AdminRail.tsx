"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

// Targets don't exist until Phase 13 (admin dashboard); the rail's visual
// shape is what this phase owns. Kitchen-sink only — not mounted in AppShell yet.
const ADMIN_LINKS = [
  { href: "/admin/hackathons", label: "Hackathons" },
  { href: "/admin/submissions", label: "Submissions" },
  { href: "/admin/rankings", label: "Rankings" },
];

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
                  "block border-l-2 px-s4 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] transition-colors",
                  active
                    ? "border-signal bg-signal-wash text-txt-hi"
                    : "border-transparent text-txt-mid hover:text-txt-hi",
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
