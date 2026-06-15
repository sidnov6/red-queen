"use client";

import { useMemo, useState } from "react";

export interface Series {
  key: string;
  label: string;
  color: string;
  values: (number | null)[];
  area?: boolean;
  dashed?: boolean;
}

interface Props {
  series: Series[];
  xLabels?: (string | number)[];
  height?: number;
  yMin?: number;
  yMax?: number;
  yTicks?: number;
  bands?: { from: number; to: number; color: string; label?: string }[];
  markers?: { x: number; color: string; label?: string }[];
  formatY?: (v: number) => string;
  xTitle?: string;
}

// Smooth path via Catmull-Rom → cubic Bézier.
function smoothPath(pts: [number, number][]): string {
  if (pts.length === 0) return "";
  if (pts.length === 1) return `M ${pts[0][0]} ${pts[0][1]}`;
  let d = `M ${pts[0][0]} ${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[i + 2] || p2;
    const c1x = p1[0] + (p2[0] - p0[0]) / 6;
    const c1y = p1[1] + (p2[1] - p0[1]) / 6;
    const c2x = p2[0] - (p3[0] - p1[0]) / 6;
    const c2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C ${c1x} ${c1y} ${c2x} ${c2y} ${p2[0]} ${p2[1]}`;
  }
  return d;
}

export function LineChart({
  series, xLabels, height = 240, yMin = 0, yMax = 1, yTicks = 4,
  bands = [], markers = [], formatY = (v) => v.toFixed(2), xTitle,
}: Props) {
  const W = 760, H = height;
  const padL = 44, padR = 16, padT = 16, padB = 28;
  const innerW = W - padL - padR;
  const innerH = H - padT - padB;
  const n = Math.max(1, ...series.map((s) => s.values.length));
  const [hover, setHover] = useState<number | null>(null);

  const xAt = (i: number) => padL + (n <= 1 ? innerW / 2 : (i / (n - 1)) * innerW);
  const yAt = (v: number) => padT + innerH - ((v - yMin) / (yMax - yMin || 1)) * innerH;

  const built = useMemo(
    () =>
      series.map((s) => {
        const pts = s.values
          .map((v, i) => (v === null || Number.isNaN(v) ? null : ([xAt(i), yAt(v)] as [number, number])))
          .filter(Boolean) as [number, number][];
        return { ...s, pts, path: smoothPath(pts) };
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [series, n, yMin, yMax, height]
  );

  const ticks = Array.from({ length: yTicks + 1 }, (_, i) => yMin + (i / yTicks) * (yMax - yMin));

  return (
    <div className="w-full">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" style={{ overflow: "visible" }}
        onMouseLeave={() => setHover(null)}>
        <defs>
          {built.map((s) => (
            <linearGradient key={s.key} id={`grad-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity="0.28" />
              <stop offset="100%" stopColor={s.color} stopOpacity="0" />
            </linearGradient>
          ))}
        </defs>

        {/* collapse bands */}
        {bands.map((b, i) => (
          <g key={i}>
            <rect x={padL} y={yAt(b.to)} width={innerW} height={Math.abs(yAt(b.from) - yAt(b.to))}
              fill={b.color} opacity={0.06} />
            {b.label && (
              <text x={padL + 6} y={yAt(b.to) + 12} fontSize="9" fill={b.color} opacity={0.6}
                className="mono">{b.label}</text>
            )}
          </g>
        ))}

        {/* gridlines + y ticks */}
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={padL} y1={yAt(t)} x2={W - padR} y2={yAt(t)}
              stroke="rgba(255,255,255,0.06)" strokeWidth="1" />
            <text x={padL - 8} y={yAt(t) + 3} textAnchor="end" fontSize="9.5"
              fill="var(--text-faint)" className="mono">{formatY(t)}</text>
          </g>
        ))}

        {/* markers (e.g. promotions) */}
        {markers.map((m, i) => (
          <line key={i} x1={xAt(m.x)} y1={padT} x2={xAt(m.x)} y2={padT + innerH}
            stroke={m.color} strokeOpacity={0.5} strokeWidth="1.5" strokeDasharray="2 3" />
        ))}

        {/* areas + lines */}
        {built.map((s) => (
          <g key={s.key}>
            {s.area && s.pts.length > 1 && (
              <path
                d={`${s.path} L ${s.pts[s.pts.length - 1][0]} ${padT + innerH} L ${s.pts[0][0]} ${padT + innerH} Z`}
                fill={`url(#grad-${s.key})`} />
            )}
            <path d={s.path} fill="none" stroke={s.color} strokeWidth="2.4"
              strokeLinecap="round" strokeLinejoin="round"
              strokeDasharray={s.dashed ? "5 4" : undefined}
              style={{ filter: `drop-shadow(0 0 6px ${s.color}55)` }} />
          </g>
        ))}

        {/* hover layer */}
        {Array.from({ length: n }).map((_, i) => (
          <rect key={i} x={xAt(i) - innerW / (2 * n)} y={padT} width={innerW / n} height={innerH}
            fill="transparent" onMouseEnter={() => setHover(i)} />
        ))}

        {hover !== null && (
          <g>
            <line x1={xAt(hover)} y1={padT} x2={xAt(hover)} y2={padT + innerH}
              stroke="rgba(255,255,255,0.22)" strokeWidth="1" />
            {built.map((s) => {
              const v = s.values[hover];
              if (v === null || v === undefined || Number.isNaN(v)) return null;
              return <circle key={s.key} cx={xAt(hover)} cy={yAt(v)} r="3.5" fill={s.color}
                stroke="#0b0d14" strokeWidth="1.5" />;
            })}
          </g>
        )}

        {/* x labels (sparse) */}
        {xLabels && xLabels.map((l, i) => {
          const show = n <= 12 || i % Math.ceil(n / 10) === 0 || i === n - 1;
          if (!show) return null;
          return <text key={i} x={xAt(i)} y={H - 8} textAnchor="middle" fontSize="9.5"
            fill="var(--text-faint)" className="mono">{l}</text>;
        })}
      </svg>

      {/* hover readout */}
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 mt-2 px-1">
        {built.map((s) => (
          <div key={s.key} className="flex items-center gap-2 text-[11.5px]">
            <span className="dot" style={{ background: s.color }} />
            <span className="text-dim">{s.label}</span>
            <span className="mono tabular" style={{ color: s.color }}>
              {hover !== null && s.values[hover] != null && !Number.isNaN(s.values[hover] as number)
                ? formatY(s.values[hover] as number)
                : "—"}
            </span>
          </div>
        ))}
        {xTitle && <span className="ml-auto kicker">{xTitle}</span>}
      </div>
    </div>
  );
}
