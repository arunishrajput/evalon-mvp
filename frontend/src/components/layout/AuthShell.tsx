import Link from "next/link";
import type { ReactNode } from "react";
import { AuroraBackdrop } from "./AuroraBackdrop";

export interface AuthShellProps {
  title: string;
  children: ReactNode;
}

/** Minimal centered chrome for /auth/login and /auth/register — no top-bar
 * nav (there's no session yet), just the wordmark. Using the full `AppShell`
 * here would show its unauthenticated "Log in / Register" nav links, which
 * on the login page itself is a "Log in" link pointing back at the page
 * you're already on, and on the register page duplicates the in-form
 * "Log in" link below. Carries the same ambient AuroraBackdrop as the home
 * page (quieter `ambient` variant) for visual consistency at every
 * unauthenticated entry point. */
export function AuthShell({ title, children }: AuthShellProps) {
  return (
    <div className="relative flex min-h-screen flex-col items-center overflow-hidden bg-ink-0 px-s4 py-s8">
      <AuroraBackdrop variant="ambient" />
      <Link href="/" className="relative flex items-center gap-s2">
        <span className="evalon-sticker flex h-8 w-8 items-center justify-center rounded-chip bg-pop text-[13px] font-bold text-txt-inv shadow-[2px_2px_0_0_var(--pop2-glow)]">
          E
        </span>
        <span className="font-display text-[17px] font-bold tracking-tight text-txt-hi">Evalon</span>
      </Link>
      <div className="relative mt-s8 w-full max-w-[420px] rounded-modal border-2 border-rule bg-ink-50 p-s6 shadow-[6px_6px_0_0_var(--signal-glow)]">
        <h1 className="font-display text-[26px] font-bold leading-[1.2] text-txt-hi">{title}</h1>
        {children}
      </div>
    </div>
  );
}
