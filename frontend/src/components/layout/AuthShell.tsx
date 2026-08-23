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
      <Link href="/" className="relative font-data text-sm font-medium tracking-[0.18em] text-txt-hi">
        EVALON
      </Link>
      <div className="relative mt-s8 w-full max-w-[400px]">
        <h1 className="font-prose text-[24px] font-semibold leading-[1.3] text-txt-hi">{title}</h1>
        {children}
      </div>
    </div>
  );
}
