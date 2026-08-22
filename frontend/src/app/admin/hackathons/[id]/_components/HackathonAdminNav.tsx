"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

/** In-page sub-nav for one hackathon's admin views — the rail (`AdminRail`) only goes as deep as `/admin/hackathons`. */
export function HackathonAdminNav({ hackathonId }: { hackathonId: string }) {
  const pathname = usePathname();
  const base = `/admin/hackathons/${hackathonId}`;
  const tabs = [
    { href: base, label: "Overview" },
    { href: `${base}/dashboard`, label: "Dashboard" },
    { href: `${base}/rankings`, label: "Rankings" },
    { href: `${base}/compare`, label: "Compare" },
  ];

  return (
    <nav className="mb-s6 flex items-center gap-s5 border-b border-rule">
      {tabs.map((tab) => {
        const active = pathname === tab.href;
        return (
          <Link
            key={tab.href}
            href={tab.href}
            className={cn(
              "font-data -mb-px border-b-2 border-transparent px-s1 py-s3 text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo transition-colors duration-fast",
              "hover:text-txt-mid",
              active && "border-signal text-txt-hi",
            )}
          >
            {tab.label}
          </Link>
        );
      })}
    </nav>
  );
}
