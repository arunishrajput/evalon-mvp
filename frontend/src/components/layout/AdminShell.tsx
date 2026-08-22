import type { ReactNode } from "react";
import { AppShell } from "./AppShell";
import { AdminRail } from "./AdminRail";

/**
 * `AppShell`'s top bar full-width, with the 200px `AdminRail` beside content
 * below it — design system §7 ("Admin routes get a 200px left rail"). Every
 * admin page uses this instead of bare `AppShell`, the same way every
 * participant page composes `AppShell` directly (no shared route-level
 * `layout.tsx` in this app beyond the root).
 */
export function AdminShell({ children, hackathonContext }: { children: ReactNode; hackathonContext?: string }) {
  return (
    <AppShell hackathonContext={hackathonContext}>
      <div className="mx-auto flex max-w-[1280px]">
        <div className="hidden sm:block">
          <AdminRail />
        </div>
        <div className="min-w-0 flex-1 px-s4 py-s6 sm:px-s5">{children}</div>
      </div>
    </AppShell>
  );
}
