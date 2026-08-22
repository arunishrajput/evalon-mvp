"use client";

import * as React from "react";
import { Radar, PolarAngleAxis, PolarGrid, PolarRadiusAxis, RadarChart, ResponsiveContainer } from "recharts";
import { EvidencePopover } from "./EvidencePopover";

export interface RadarCriterionDatum {
  criterion: string;
  score: number;
  average: number;
  derivation: "ai" | "fallback";
  evidence: [string, string];
}

export interface ScoreRadarChartProps {
  data: RadarCriterionDatum[];
  className?: string;
}

const MOBILE_BREAKPOINT_PX = 640;
const TICK_BOX_H = 28;
const TICK_BOX_W_DESKTOP = 130;
const TICK_BOX_W_MOBILE = 56;

function useIsMobile(): boolean {
  const [isMobile, setIsMobile] = React.useState(false);

  React.useEffect(() => {
    const mql = window.matchMedia(`(max-width: ${MOBILE_BREAKPOINT_PX}px)`);
    setIsMobile(mql.matches);
    const listener = (event: MediaQueryListEvent) => setIsMobile(event.matches);
    mql.addEventListener("change", listener);
    return () => mql.removeEventListener("change", listener);
  }, []);

  return isMobile;
}

function usePrintMode(): boolean {
  const [printing, setPrinting] = React.useState(false);

  React.useEffect(() => {
    const update = () => setPrinting(document.body.classList.contains("printing"));
    update();
    const observer = new MutationObserver(update);
    observer.observe(document.body, { attributes: true, attributeFilter: ["class"] });
    return () => observer.disconnect();
  }, []);

  return printing;
}

interface AxisTickProps {
  x?: number;
  y?: number;
  payload?: { value: string };
  data: RadarCriterionDatum[];
  isMobile: boolean;
}

/**
 * A radar tick rendered as a real HTML button (via `foreignObject`) so the
 * shared `EvidencePopover` — hover-after-200ms and click/tap alike — can
 * mount on it directly, per design system §5 ("one popover component, five
 * mount points," which includes every radar axis label).
 */
function AxisTick({ x = 0, y = 0, payload, data, isMobile }: AxisTickProps) {
  const value = payload?.value ?? "";
  const datum = data.find((d) => d.criterion === value);
  const label = isMobile ? value.slice(0, 3).toUpperCase() : value;
  const boxW = isMobile ? TICK_BOX_W_MOBILE : TICK_BOX_W_DESKTOP;

  const text = (
    <span className="block truncate text-center font-data text-[11px] font-medium uppercase leading-none tracking-[0.08em] text-txt-mid">
      {label}
    </span>
  );

  return (
    <g transform={`translate(${x - boxW / 2},${y - TICK_BOX_H / 2})`}>
      <foreignObject width={boxW} height={TICK_BOX_H} style={{ overflow: "visible" }}>
        {datum ? (
          <EvidencePopover label={datum.criterion} score={datum.score} evidence={datum.evidence} derivation={datum.derivation}>
            <span className="flex h-full w-full items-center justify-center rounded-chip hover:text-txt-hi">
              {text}
            </span>
          </EvidencePopover>
        ) : (
          <div className="flex h-full w-full items-center justify-center">{text}</div>
        )}
      </foreignObject>
    </g>
  );
}

/**
 * Two overlays — this submission (solid signal) and the field average
 * (dashed amber) — per design system §5. A visually-hidden `<table>` twin
 * carries the same numbers for screen readers; `isAnimationActive` is tied
 * to print mode since Recharts prints mid-animation as a blank SVG otherwise
 * (design system §9, CLAUDE.md §9 trap 8).
 */
export function ScoreRadarChart({ data, className }: ScoreRadarChartProps) {
  const isMobile = useIsMobile();
  const printing = usePrintMode();

  return (
    <div className={className}>
      <div style={{ width: "100%", maxWidth: isMobile ? "100%" : 600, height: isMobile ? 320 : 400 }}>
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={data} outerRadius={isMobile ? "60%" : "70%"}>
            <PolarGrid stroke="var(--rule)" strokeDasharray="0" />
            <PolarAngleAxis
              dataKey="criterion"
              tick={(tickProps: AxisTickProps) => <AxisTick {...tickProps} data={data} isMobile={isMobile} />}
            />
            <PolarRadiusAxis
              angle={30}
              domain={[0, 100]}
              tick={{ fill: "var(--text-lo)", fontSize: 10, fontFamily: "var(--font-data)" }}
              axisLine={false}
            />
            <Radar
              name="This submission"
              dataKey="score"
              stroke="var(--signal)"
              fill="var(--signal)"
              fillOpacity={0.22}
              strokeWidth={2}
              isAnimationActive={!printing}
            />
            <Radar
              name="Field average"
              dataKey="average"
              stroke="var(--warn)"
              fill="var(--warn)"
              fillOpacity={0.06}
              strokeWidth={1}
              strokeDasharray="3 3"
              isAnimationActive={!printing}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      <ul className="mt-s3 flex items-center gap-s5">
        <li className="flex items-center gap-s2">
          <span className="h-0 w-[16px] border-t-2 border-signal" />
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
            This submission
          </span>
        </li>
        <li className="flex items-center gap-s2">
          <span className="h-0 w-[16px] border-t border-dashed border-warn" />
          <span className="font-data text-[11px] font-medium uppercase leading-none tracking-[0.14em] text-txt-mid">
            Field average
          </span>
        </li>
      </ul>

      <table className="sr-only">
        <caption>Score by criterion, this submission vs. the field average</caption>
        <thead>
          <tr>
            <th scope="col">Criterion</th>
            <th scope="col">This submission</th>
            <th scope="col">Field average</th>
          </tr>
        </thead>
        <tbody>
          {data.map((row) => (
            <tr key={row.criterion}>
              <th scope="row">{row.criterion}</th>
              <td>{row.score.toFixed(1)}</td>
              <td>{row.average.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
