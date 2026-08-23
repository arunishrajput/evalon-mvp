import { cn } from "@/lib/utils";

export interface AuroraBackdropProps {
  /** "hero" (4 blobs, glow-tier opacity) for the home page. "ambient" (2
   * blobs, wash-tier opacity) for auth/browse entry points. "subtle" (1 blob,
   * barely-there) for headers on data-adjacent pages (evaluation, mentor,
   * leaderboard) where the content below needs to stay legible. */
  variant?: "hero" | "ambient" | "subtle";
  className?: string;
}

const BLOBS = {
  hero: [
    { color: "var(--signal-glow)", pos: "-top-1/4 left-1/4 h-[560px] w-[560px]", delay: "0s", duration: "26s" },
    { color: "var(--pop2-glow)", pos: "top-1/3 -right-1/4 h-[480px] w-[480px]", delay: "-9s", duration: "30s" },
    { color: "var(--cyan-glow)", pos: "-bottom-1/4 left-1/3 h-[420px] w-[420px]", delay: "-17s", duration: "34s" },
    { color: "var(--pop-glow)", pos: "bottom-0 right-1/4 h-[320px] w-[320px]", delay: "-22s", duration: "38s" },
  ],
  ambient: [
    { color: "var(--signal-wash)", pos: "-top-1/3 left-1/4 h-[420px] w-[420px]", delay: "0s", duration: "28s" },
    { color: "var(--pop2-wash)", pos: "bottom-0 -right-1/4 h-[380px] w-[380px]", delay: "-10s", duration: "32s" },
  ],
  subtle: [{ color: "var(--signal-wash)", pos: "-top-1/3 left-1/3 h-[360px] w-[360px]", delay: "0s", duration: "30s" }],
} as const;

/**
 * Absolutely-positioned, heavily-blurred gradient-color blobs with a slow
 * ambient drift — the aurora-mesh backdrop for marketing-adjacent and
 * page-header surfaces. `aria-hidden`, `pointer-events-none`, no text
 * content. CSS-only animation, covered by the global `prefers-reduced-motion`
 * override in globals.css. Not mounted in `AppShell` — dense data regions
 * (tables, charts, tabs) stay visually quiet regardless of variant; scope
 * this to a header-height wrapper on data-heavy pages, not the full page.
 */
export function AuroraBackdrop({ variant = "hero", className }: AuroraBackdropProps) {
  return (
    <div aria-hidden="true" className={cn("no-print pointer-events-none absolute inset-0 overflow-hidden", className)}>
      {BLOBS[variant].map((blob, i) => (
        <div
          key={i}
          className={cn("evalon-aurora-blob absolute rounded-full blur-[110px]", blob.pos)}
          style={{ backgroundColor: blob.color, animationDelay: blob.delay, animationDuration: blob.duration }}
        />
      ))}
    </div>
  );
}
