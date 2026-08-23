import type { ReactNode } from "react";
import { AppShell } from "./AppShell";
import { AdminRail } from "./AdminRail";
import { AuroraBackdrop } from "./AuroraBackdrop";

/**
 * `AppShell`'s top bar full-width, with the 200px `AdminRail` beside content
 * below it — design system §7 ("Admin routes get a 200px left rail"). Every
 * admin page uses this instead of bare `AppShell`, the same way every
 * participant page composes `AppShell` directly (no shared route-level
 * `layout.tsx` in this app beyond the root).
 *
 * Carries the same ambient `AuroraBackdrop` used on the home/auth entry
 * points, dialed down further (`opacity-50` on top of its already-quieter
 * `ambient` variant) — enough for the identity to read behind dense tables
 * without competing with them.
 */
export function AdminShell({ children, hackathonContext }: { children: ReactNode; hackathonContext?: string }) {
  return (
    <AppShell hackathonContext={hackathonContext}>
      <div className="relative overflow-hidden">
        <AuroraBackdrop variant="ambient" className="opacity-50" />
        <div className="relative z-10 mx-auto flex max-w-[1280px]">
          <div className="hidden sm:block">
            <AdminRail />
          </div>
          <div className="min-w-0 flex-1 px-s4 py-s6 sm:px-s5">{children}</div>
        </div>
      </div>
    </AppShell>
  );
}
