"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { OWN_RECALL, type Recall, fmtDate, fmtNum } from "@/lib/types";

type Props = {
  supplier: string;
  recalls: Recall[]; // all recalls naming this supplier
  onSelect?: (id: string) => void;
};

const ROW_H = 30;
const LABEL_W = 168;
const PAD_TOP = 8;
const AXIS_H = 26;
const R = 5; // 10px markers

/** One row per carmaker, one dot per recall, placed by report date.
 *  The earliest public recall naming the supplier is the "first signal". */
export default function Timeline({ supplier, recalls, onSelect }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [hover, setHover] = useState<{ r: Recall; x: number; y: number } | null>(null);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(240, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const { rows, first, x0, x1, years } = useMemo(() => {
    const sorted = [...recalls].sort((a, b) => a.date.localeCompare(b.date));
    const order: string[] = [];
    for (const r of sorted) if (!order.includes(r.carmaker)) order.push(r.carmaker);
    const y0 = Number(sorted[0].date.slice(0, 4));
    const y1 = Number(sorted[sorted.length - 1].date.slice(0, 4)) + 1;
    const ys: number[] = [];
    for (let y = y0; y <= y1; y++) ys.push(y);
    return {
      rows: order.map((cm) => ({ carmaker: cm, items: sorted.filter((r) => r.carmaker === cm) })),
      first: sorted[0],
      x0: Date.UTC(y0, 0, 1),
      x1: Date.UTC(y1, 0, 1),
      years: ys,
    };
  }, [recalls]);

  const narrow = width < 560;
  const labelW = narrow ? 84 : LABEL_W;
  const plotW = width - labelW - 12;
  const x = (iso: string) => labelW + ((Date.parse(iso) - x0) / (x1 - x0)) * plotW;
  const height = PAD_TOP + rows.length * ROW_H + AXIS_H;
  const tickEvery = years.length > 9 || (narrow && years.length > 5) ? 2 : 1;

  return (
    <div className="viz" ref={wrap}>
      <p className="viz-title">Recalls naming {supplier}, by carmaker and report date</p>
      <div className="legend" aria-hidden="true">
        <span><i className="swatch" style={{ background: "var(--series-2)" }} />First public recall naming {supplier}</span>
        <span><i className="swatch" style={{ background: "var(--series-1)" }} />Later recalls</span>
      </div>
      <svg width={width} height={height} role="img"
        aria-label={`Timeline of ${recalls.length} recalls naming ${supplier} across ${rows.length} carmakers. The table below lists them.`}>
        {years.map((y, i) => {
          const xx = labelW + ((Date.UTC(y, 0, 1) - x0) / (x1 - x0)) * plotW;
          return (
            <g key={y}>
              <line x1={xx} x2={xx} y1={PAD_TOP - 4} y2={height - AXIS_H} stroke="var(--grid)" strokeWidth={1} />
              {i % tickEvery === 0 && i < years.length - 1 && (
                <text x={xx + 3} y={height - 8} fontSize={12} fill="var(--text-2)" style={{ fontVariantNumeric: "tabular-nums" }}>{y}</text>
              )}
            </g>
          );
        })}
        <line x1={labelW} x2={labelW + plotW} y1={height - AXIS_H} y2={height - AXIS_H} stroke="var(--axis)" strokeWidth={1} />
        {rows.map((row, i) => {
          const cy = PAD_TOP + i * ROW_H + ROW_H / 2;
          const label = row.carmaker === OWN_RECALL ? (narrow ? "Own recalls" : `${supplier} (own recalls)`) : row.carmaker;
          return (
            <g key={row.carmaker}>
              <text x={labelW - 10} y={cy + 4} textAnchor="end" fontSize={narrow ? 12 : 13} fill="var(--text)">
                {label.length > (narrow ? 11 : 22) ? label.slice(0, narrow ? 10 : 21) + "…" : label}
              </text>
              <line x1={labelW} x2={labelW + plotW} y1={cy} y2={cy} stroke="var(--grid)" strokeWidth={1} strokeDasharray="2 4" />
              {row.items.map((r) => {
                const cx = x(r.date);
                const isFirst = r.id === first.id;
                return (
                  <g key={r.id} style={{ cursor: onSelect ? "pointer" : "default" }}
                    onMouseEnter={() => setHover({ r, x: cx, y: cy })}
                    onMouseLeave={() => setHover(null)}
                    onFocus={() => setHover({ r, x: cx, y: cy })}
                    onBlur={() => setHover(null)}
                    onClick={() => onSelect?.(r.id)}
                    tabIndex={0} role="button" aria-label={`${r.id}, ${r.carmaker}, ${fmtDate(r.date)}`}>
                    <circle cx={cx} cy={cy} r={12} fill="transparent" />
                    <circle cx={cx} cy={cy} r={R} fill={isFirst ? "var(--series-2)" : "var(--series-1)"}
                      stroke="var(--surface)" strokeWidth={2} />
                  </g>
                );
              })}
              {row.items.some((r) => r.id === first.id) && (
                <text x={Math.min(x(first.date) + 10, labelW + plotW - 4)} y={cy - 8} fontSize={12} fill="var(--text-2)"
                  textAnchor={x(first.date) + 120 > labelW + plotW ? "end" : "start"}>
                  {first.id} · {fmtDate(first.date)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {hover && (
        <div className="tooltip" style={{
          left: Math.min(Math.max(hover.x - 110, 0), width - 230),
          top: hover.y + 50 + (hover.y > height - 90 ? -150 : 0),
        }}>
          <div className="t-head">{hover.r.id} · {hover.r.carmaker === OWN_RECALL ? `${supplier} (own recall)` : hover.r.carmaker}</div>
          <div className="t-row">{fmtDate(hover.r.date)} · {fmtNum(hover.r.units)} units</div>
          <div className="t-row">{hover.r.models.slice(0, 2).join("; ")}{hover.r.models.length > 2 ? ` and ${hover.r.models.length - 2} more` : ""}</div>
          <div className="t-row">Supplier as written: {hover.r.supplierAsWritten || "–"}</div>
        </div>
      )}
    </div>
  );
}
