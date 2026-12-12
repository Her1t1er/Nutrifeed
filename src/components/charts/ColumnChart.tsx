import { useState } from 'react';
import { useWidth, niceMax } from './useWidth';

export interface Column { key: string; label: string; value: number; tooltip: string }

const M = { top: 14, right: 8, bottom: 30, left: 36 };

/** Single-series column chart with rounded data-ends, 2px gaps and per-bar tooltips. */
export function ColumnChart({ data, height = 200, ariaLabel }: { data: Column[]; height?: number; ariaLabel: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  if (data.length === 0) return null;
  const w = width - M.left - M.right;
  const h = height - M.top - M.bottom;
  const yMax = niceMax(Math.max(...data.map((d) => d.value)), 4);
  const slot = w / data.length;
  const bw = Math.min(36, Math.max(6, slot - 2 - slot * 0.3));
  const sy = (v: number) => M.top + h - (v / yMax) * h;
  const every = Math.ceil(data.length / (width < 420 ? 4 : 8));

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={height} role="img" aria-label={ariaLabel} onMouseLeave={() => setHover(null)}>
        {[0, 1, 2, 3, 4].map((i) => {
          const v = (yMax / 4) * i;
          return (
            <g key={i}>
              <line x1={M.left} x2={width - M.right} y1={sy(v)} y2={sy(v)} className="chart-grid" />
              <text x={M.left - 8} y={sy(v)} className="chart-tick" textAnchor="end" dominantBaseline="middle">{v}</text>
            </g>
          );
        })}
        {data.map((d, i) => {
          const x = M.left + slot * i + (slot - bw) / 2;
          const y = sy(d.value);
          const bh = M.top + h - y;
          const r = Math.min(4, bh, bw / 2);
          return (
            <g key={d.key} onMouseEnter={() => setHover(i)} onTouchStart={() => setHover(i)}>
              <rect x={M.left + slot * i} y={M.top} width={slot} height={h} fill="transparent" />
              {bh > 0 && (
                <path className={`chart-bar ${hover === i ? 'hover' : ''}`}
                  d={`M${x},${y + bh}V${y + r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + r}V${y + bh}Z`} />
              )}
              {i % every === 0 && <text x={x + bw / 2} y={height - 8} className="chart-tick" textAnchor="middle">{d.label}</text>}
            </g>
          );
        })}
        <line x1={M.left} x2={width - M.right} y1={M.top + h} y2={M.top + h} className="chart-axis" />
      </svg>
      {hover !== null && (
        <div className="chart-tooltip" style={{ left: Math.min(Math.max(M.left + slot * hover + slot / 2, 80), width - 80), top: Math.max(sy(data[hover].value) - 12, 0) }}>
          <strong>{data[hover].tooltip}</strong>
          <span>{data[hover].label}</span>
        </div>
      )}
    </div>
  );
}
