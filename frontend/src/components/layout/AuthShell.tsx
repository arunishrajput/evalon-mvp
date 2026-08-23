import Link from "next/link";
import type { ReactNode } from "react";

export interface AuthShellProps {
  title: string;
  children: ReactNode;
}

/** Minimal centered chrome for /auth/login and /auth/register — no top-bar
 * nav (there's no session yet), just the wordmark. Using the full `AppShell`
 * here would show its unauthenticated "Log in / Register" nav links, which
 * on the login page itself is a "Log in" link pointing back at the page
 * you're already on, and on the register page duplicates the in-form
 * "Log in" link below. */
export function AuthShell({ title, children }: AuthShellProps) {
  return (
    <div className="flex min-h-screen flex-col items-center bg-ink-0 px-s4 py-s8">
      <Link href="/" className="font-data text-sm font-medium tracking-[0.18em] text-txt-hi">
        EVALON
      </Link>
      <div className="mt-s8 w-full max-w-[400px]">
        <h1 className="font-prose text-[24px] font-semibold leading-[1.3] text-txt-hi">{title}</h1>
        {children}
      </div>
    </div>
  );
}
