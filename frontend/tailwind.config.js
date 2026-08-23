/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          0: "var(--ink-000)",
          50: "var(--ink-050)",
          100: "var(--ink-100)",
          200: "var(--ink-200)",
        },
        rule: {
          DEFAULT: "var(--rule)",
          strong: "var(--rule-strong)",
          signal: "var(--rule-signal)",
        },
        txt: {
          hi: "var(--text-hi)",
          mid: "var(--text-mid)",
          lo: "var(--text-lo)",
          inv: "var(--text-inv)",
        },
        signal: {
          DEFAULT: "var(--signal)",
          dim: "var(--signal-dim)",
          wash: "var(--signal-wash)",
        },
        warn: {
          DEFAULT: "var(--warn)",
          dim: "var(--warn-dim)",
          wash: "var(--warn-wash)",
        },
        fail: {
          DEFAULT: "var(--fail)",
          wash: "var(--fail-wash)",
        },
        ok: {
          DEFAULT: "var(--ok)",
          wash: "var(--ok-wash)",
        },
        violet: {
          DEFAULT: "var(--violet)",
          dim: "var(--violet-dim)",
          wash: "var(--violet-wash)",
        },
        cyan: {
          DEFAULT: "var(--cyan)",
          dim: "var(--cyan-dim)",
          wash: "var(--cyan-wash)",
        },
      },
      backgroundImage: {
        aurora: "var(--gradient-aurora)",
        cta: "var(--gradient-cta)",
      },
      fontFamily: {
        data: ["var(--font-data)"],
        prose: ["var(--font-prose)"],
      },
      borderRadius: {
        chip: "2px",
        card: "6px",
        modal: "10px",
      },
      spacing: {
        s1: "4px",
        s2: "8px",
        s3: "12px",
        s4: "16px",
        s5: "24px",
        s6: "32px",
        s7: "48px",
        s8: "64px",
        s9: "96px",
      },
      transitionTimingFunction: {
        evalon: "cubic-bezier(.2,.8,.2,1)",
      },
      transitionDuration: {
        fast: "120ms",
        base: "200ms",
        slow: "400ms",
      },
    },
  },
  plugins: [],
};
