"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth";

export interface TopBarProps {
  /** Centered, label-styled hackathon context. Omitted on routes with none. */
  hackathonContext?: string;
}

/**
 * 64px top bar: EVALON wordmark (rotated sticker mark) left, hackathon
 * context centered, user menu right, one hairline beneath.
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
    <header className="no-print flex h-16 items-center justify-between border-b-2 border-rule bg-ink-0/80 px-s5 backdrop-blur">
      <Link href="/" className="group flex items-center gap-s2">
        <span className="evalon-sticker flex h-8 w-8 items-center justify-center rounded-chip bg-pop text-[13px] font-bold text-txt-inv shadow-[2px_2px_0_0_var(--pop2-glow)]">
          E
        </span>
        <span className="font-display text-[17px] font-bold tracking-tight text-txt-hi transition-colors duration-fast ease-evalon group-hover:text-pop">
          Evalon
        </span>
      </Link>

      {hackathonContext && (
        <span className="hidden rounded-chip border-2 border-rule bg-ink-50 px-s4 py-s1 font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-mid sm:inline-block">
          {hackathonContext}
        </span>
      )}

      <nav className="flex items-center gap-s4">
        {user ? (
          <>
            <span className="hidden font-data text-[11px] font-medium uppercase tracking-[0.14em] text-txt-mid sm:inline">
              {user.full_name ?? user.email} · {user.role}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-chip border-2 border-transparent px-s3 py-s1 font-prose text-[13px] font-medium text-txt-mid transition-all duration-fast ease-evalon hover:border-rule-strong hover:text-txt-hi"
            >
              Log out
            </button>
          </>
        ) : (
          <>
            <Link
              href="/auth/login"
              className="rounded-chip px-s3 py-s1 font-prose text-[13px] font-medium text-txt-mid transition-colors hover:text-txt-hi"
            >
              Log in
            </Link>
            <Link
              href="/auth/register"
              className="rounded-chip bg-pop px-s4 py-s2 font-prose text-[13px] font-semibold text-txt-inv shadow-[3px_3px_0_0_var(--pop2-glow)] transition-all duration-fast ease-evalon hover:-translate-y-0.5 hover:shadow-[5px_5px_0_0_var(--pop2-glow)]"
            >
              Register
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}
