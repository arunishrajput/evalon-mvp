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
        pop: {
          DEFAULT: "var(--pop)",
          dim: "var(--pop-dim)",
          wash: "var(--pop-wash)",
        },
        pop2: {
          DEFAULT: "var(--pop2)",
          dim: "var(--pop2-dim)",
          wash: "var(--pop2-wash)",
        },
        gold: {
          DEFAULT: "var(--gold)",
          dim: "var(--gold-dim)",
          wash: "var(--gold-wash)",
        },
        silver: {
          DEFAULT: "var(--silver)",
          dim: "var(--silver-dim)",
          wash: "var(--silver-wash)",
        },
        bronze: {
          DEFAULT: "var(--bronze)",
          dim: "var(--bronze-dim)",
          wash: "var(--bronze-wash)",
        },
      },
      backgroundImage: {
        aurora: "var(--gradient-aurora)",
        cta: "var(--gradient-cta)",
        pop: "var(--gradient-pop)",
      },
      fontFamily: {
        display: ["var(--font-display)"],
        data: ["var(--font-data)"],
        prose: ["var(--font-prose)"],
      },
      borderRadius: {
        chip: "var(--r-chip)",
        card: "var(--r-card)",
        modal: "var(--r-modal)",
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
        bounce: "cubic-bezier(.34,1.56,.64,1)",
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
