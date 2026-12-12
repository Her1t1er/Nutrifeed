import { useState } from 'react';
import { useWidth, niceMax } from './useWidth';

export interface LinePoint { x: number; y: number; label: string; detail?: string }

const M = { top: 14, right: 16, bottom: 30, left: 44 };

/** Single-series line chart with markers, recessive grid, and a crosshair tooltip. */
export function LineChart({ data, height = 220, unit, ariaLabel, formatX, digits = 0 }: {
  data: LinePoint[]; height?: number; unit: string; ariaLabel: string; formatX: (x: number) => string; digits?: number;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  if (data.length === 0) return null;

  const w = width - M.left - M.right;
  const h = height - M.top - M.bottom;
  const xs = data.map((d) => d.x);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const yMax = niceMax(Math.max(...data.map((d) => d.y)));
  const sx = (x: number) => M.left + (maxX === minX ? w / 2 : ((x - minX) / (maxX - minX)) * w);
  const sy = (y: number) => M.top + h - (y / yMax) * h;
  const path = data.map((d, i) => `${i ? 'L' : 'M'}${sx(d.x).toFixed(1)},${sy(d.y).toFixed(1)}`).join('');
  const ticksY = [0, 1, 2, 3, 4].map((i) => (yMax / 4) * i);
  const nX = Math.min(data.length, width < 420 ? 3 : 5);
  const ticksX = nX <= 1 ? [data[0]] : Array.from({ length: nX }, (_, i) => data[Math.round((i * (data.length - 1)) / (nX - 1))]);
  const fmt = (v: number) => v.toLocaleString('en-GB', { maximumFractionDigits: digits });

  const onMove = (clientX: number, rect: DOMRect) => {
    const px = clientX - rect.left;
    let best = 0, bestD = Infinity;
    data.forEach((d, i) => { const dd = Math.abs(sx(d.x) - px); if (dd < bestD) { bestD = dd; best = i; } });
    setHover(best);
  };

  const hp = hover !== null ? data[hover] : null;

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={height} role="img" aria-label={ariaLabel}
        onMouseMove={(e) => onMove(e.clientX, e.currentTarget.getBoundingClientRect())}
        onTouchStart={(e) => onMove(e.touches[0].clientX, e.currentTarget.getBoundingClientRect())}
        onMouseLeave={() => setHover(null)}>
        {ticksY.map((v) => (
          <g key={v}>
            <line x1={M.left} x2={width - M.right} y1={sy(v)} y2={sy(v)} className="chart-grid" />
            <text x={M.left - 8} y={sy(v)} className="chart-tick" textAnchor="end" dominantBaseline="middle">{fmt(v)}</text>
          </g>
        ))}
        {ticksX.map((d, i) => (
          <text key={i} x={sx(d.x)} y={height - 8} className="chart-tick" textAnchor={i === 0 && nX > 1 ? 'start' : i === nX - 1 && nX > 1 ? 'end' : 'middle'}>{formatX(d.x)}</text>
        ))}
        <path d={path} className="chart-line" />
        {hp && <line x1={sx(hp.x)} x2={sx(hp.x)} y1={M.top} y2={M.top + h} className="chart-crosshair" />}
        {data.map((d, i) => (
          <circle key={i} cx={sx(d.x)} cy={sy(d.y)} r={hover === i ? 6 : 4} className="chart-dot" />
        ))}
      </svg>
      {hp && (
        <div className="chart-tooltip" style={{ left: Math.min(Math.max(sx(hp.x), 80), width - 80), top: Math.max(sy(hp.y) - 12, 0) }}>
          <strong>{fmt(hp.y)} {unit}</strong>
          <span>{hp.label}</span>
          {hp.detail && <span className="muted">{hp.detail}</span>}
        </div>
      )}
    </div>
  );
}
