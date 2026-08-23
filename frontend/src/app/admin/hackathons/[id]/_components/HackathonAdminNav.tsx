"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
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
    <MotionConfig reducedMotion="user">
      <nav className="mb-s6 flex items-center gap-s2 rounded-chip border-2 border-rule bg-ink-50 p-1">
        {tabs.map((tab) => {
          const active = pathname === tab.href;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              className={cn(
                "relative rounded-chip px-s4 py-s2 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-lo transition-colors duration-fast",
                "hover:text-txt-hi",
                active && "text-txt-inv",
              )}
            >
              {active && (
                <motion.span
                  layoutId="admin-nav-underline"
                  className="absolute inset-0 -z-10 rounded-chip bg-pop shadow-[2px_2px_0_0_var(--pop2-glow)]"
                  transition={{ duration: 0.3, ease: [0.2, 0.8, 0.2, 1] }}
                />
              )}
              {tab.label}
            </Link>
          );
        })}
      </nav>
    </MotionConfig>
  );
}
