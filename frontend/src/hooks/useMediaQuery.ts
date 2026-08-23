"use client";

import * as React from "react";

/** A media query's current match state, live-updated via the `change` event
 * — not just a one-time snapshot taken at mount. `false` on the server and
 * before the first client effect runs. */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = React.useState(false);

  React.useEffect(() => {
    const mql = window.matchMedia(query);
    setMatches(mql.matches);
    const listener = (event: MediaQueryListEvent) => setMatches(event.matches);
    mql.addEventListener("change", listener);
    return () => mql.removeEventListener("change", listener);
  }, [query]);

  return matches;
}
