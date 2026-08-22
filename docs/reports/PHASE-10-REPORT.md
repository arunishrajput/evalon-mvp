# Phase 10 — Design system, Verdict, degradation set, app shell

**Completed:** 2026-08-22 · **Clock:** H21 · **Tag:** `demo-safe-10`

## What was built

Next.js 14 initialized for real (Tailwind, `next/font` Inter + JetBrains Mono, a hand-authored shadcn-style `components/ui/{button,input,label,popover}.tsx`); `globals.css` with every design-system token; `lib/types.ts` (hand-typed from the real backend Pydantic schemas) and `lib/api.ts` (one fetch wrapper, token attach, every backend `error_code` mapped to a human string); `store/auth.ts` (Zustand, token-only persistence) + `store/useAuthHydrated.ts`; **`Verdict.tsx`** — the signature component: 2-tuple evidence by construction, 3 sizes, rule-fill + count-up animation, reduced-motion-aware — and `EvidencePopover.tsx`; the full degradation set (`DegradedBanner`, `AgentAbstainedBadge`, `ModelQueueIndicator`, `EmptyState`); the app shell (`TopBar`, `AdminRail`, `AppShell`); landing page, `/auth/login`, `/auth/register`; and `/dev/kitchen-sink`.

## Architectural decisions made

`store/auth.ts` persists only `token` to `localStorage` (`user` lives in memory, refetched from `/auth/me` on load) — the hard rule is "no localStorage except the auth token"; treating `user` as a derived cache satisfies it without inventing an exception.

## Deviations from plan and why

"Role-based redirect after login" sends both roles to `/` with role-aware content rather than separate dashboard routes, since no dashboard route exists until Phase 12/13. `--font-data`/`--font-prose` resolve through `next/font`'s generated CSS variables rather than the literal font-name strings the design doc writes, since `next/font` renames the family internally — the token names/structure/role bindings are kept verbatim, only the value plumbing differs. `next.config.js` sets `eslint.ignoreDuringBuilds: true` since eslint isn't a declared dependency this phase.

## Known issues / technical debt introduced

`AdminRail` links to 3 routes that don't exist until Phase 13 (resolved then). Kitchen-sink can't demo the rows owned by `ProgressStream` (Phase 11) or the mentor composer (Phase 14) yet — stated inline. `next@14.2.18` has a known CVE per `npm install`'s own warning; not upgraded, flagged to the operator (a Phase 1 pin decision, not this phase's to make).

## Fixed mid-phase (not deferred)

A hand-rolled `hasHydrated` field driven by `onRehydrateStorage` compiled but never actually flipped to `true` in the browser — replaced with Zustand's own `persist.hasHydrated()`/`onFinishHydration()` API, which also fixed a related `next build` SSR crash. `bg-ink-050` (3 components) didn't match the Tailwind config's actual generated class (`bg-ink-50`) — an invalid class Tailwind silently drops, masking a white browser-default background on the `Input` component. Both caught live in the browser walk, not by the build or type checker.

## Testing results

```
$ npm run build   # clean, 5/5 routes prerendered
$ npm run dev     # Ready in 1379ms
$ grep hex colors / bg-white|text-gray-|bg-zinc  # both empty
```
Full browser walk of `/dev/kitchen-sink`: every §6 matrix row this phase has a component for renders with correct tokens, 0 console errors. `EvidencePopover` hover-after-200ms on the hero Verdict confirmed. Real login/logout/register end to end against the live seeded stack, session persisted across a full reload via token-only `localStorage` + live `/auth/me` refetch.

## What to build next

Phase 11 (submit flow + progress stream): `EventSource` must hit the backend origin directly, never through a Next.js rewrite (SSE buffering trap). `lib/api.ts`'s `ApiError`/`ERROR_MESSAGES` map is the one place to extend for new `error_code`s. `AppShell` already handles session rehydration on every page.
