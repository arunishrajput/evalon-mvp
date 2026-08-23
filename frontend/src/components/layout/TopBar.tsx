"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth";

export interface TopBarProps {
  /** Centered, label-styled hackathon context. Omitted on routes with none. */
  hackathonContext?: string;
}

/**
 * 56px top bar: EVALON wordmark left, hackathon context centered, user menu
 * right, one hairline beneath — design system §7.
 */
export function TopBar({ hackathonContext }: TopBarProps) {
  const router = useRouter();
  const user = useAuthStore((state) => state.user);
  const clear = useAuthStore((state) => state.clear);

  const handleLogout = () => {
    clear();
    router.push("/");
  };

  return (
    <header className="no-print flex h-14 items-center justify-between border-b border-rule px-s5">
      <Link
        href="/"
        className="font-data text-[15px] font-medium uppercase tracking-[0.18em] text-txt-hi transition-colors duration-fast ease-evalon hover:text-signal"
      >
        Evalon
      </Link>

      {hackathonContext && (
        <span className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-mid">
          {hackathonContext}
        </span>
      )}

      <nav className="flex items-center gap-s4">
        {user ? (
          <>
            <span className="font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-mid">
              {user.full_name ?? user.email} · {user.role}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="font-prose text-[13px] text-txt-mid transition-colors hover:text-txt-hi"
            >
              Log out
            </button>
          </>
        ) : (
          <>
            <Link href="/auth/login" className="font-prose text-[13px] text-txt-mid transition-colors hover:text-txt-hi">
              Log in
            </Link>
            <Link href="/auth/register" className="font-prose text-[13px] text-signal hover:underline">
              Register
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}
