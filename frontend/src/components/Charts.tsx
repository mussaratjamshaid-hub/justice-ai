import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CHART_COLORS } from "@/lib/format";

const tooltipStyle = {
  contentStyle: { background: "#0F1A30", border: "1px solid rgba(255,255,255,.08)", borderRadius: 12, fontSize: 12, color: "#E8EDF5" },
  itemStyle: { color: "#E8EDF5" },
  labelStyle: { color: "#A3B0C6", marginBottom: 4 },
  cursor: { fill: "rgba(255,255,255,.03)" },
};
const axis = { stroke: "#5B6886", fontSize: 11, tickLine: false, axisLine: false };

export function DonutChart({ data, nameKey, valueKey, height = 220 }: { data: Record<string, unknown>[]; nameKey: string; valueKey: string; height?: number }) {
  const total = data.reduce((s, d) => s + Number(d[valueKey] || 0), 0);
  return (
    <div className="flex flex-col items-center gap-4 sm:flex-row">
      <div className="relative" style={{ width: height, height }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey={valueKey} nameKey={nameKey} innerRadius="62%" outerRadius="92%" paddingAngle={2} stroke="none" isAnimationActive>
              {data.map((_, i) => <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />)}
            </Pie>
            <Tooltip {...tooltipStyle} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
          <div><div className="font-display text-2xl font-semibold text-white">{total}</div><div className="text-[10px] uppercase tracking-wider text-mist-500">total</div></div>
        </div>
      </div>
      <ul className="w-full space-y-1.5 text-xs">
        {data.map((d, i) => (
          <li key={i} className="flex items-center justify-between gap-3">
            <span className="flex items-center gap-2 text-mist-300"><span className="h-2.5 w-2.5 rounded-sm" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />{String(d[nameKey])}</span>
            <span className="font-semibold text-white">{String(d[valueKey])}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function TrendChart({ data, xKey, series, height = 240 }: { data: Record<string, unknown>[]; xKey: string; series: { key: string; label: string; color?: string }[]; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ left: -18, right: 8, top: 8 }}>
        <defs>
          {series.map((s, i) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color ?? CHART_COLORS[i]} stopOpacity={0.35} />
              <stop offset="100%" stopColor={s.color ?? CHART_COLORS[i]} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid stroke="rgba(255,255,255,.04)" vertical={false} />
        <XAxis dataKey={xKey} {...axis} />
        <YAxis allowDecimals={false} {...axis} />
        <Tooltip {...tooltipStyle} />
        {series.map((s, i) => (
          <Area key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color ?? CHART_COLORS[i]} strokeWidth={2} fill={`url(#g-${s.key})`} />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function BarsChart({ data, xKey, yKey, height = 240, horizontal = false }: { data: Record<string, unknown>[]; xKey: string; yKey: string; height?: number; horizontal?: boolean }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"} margin={{ left: horizontal ? 10 : -18, right: 8, top: 8 }}>
        <CartesianGrid stroke="rgba(255,255,255,.04)" vertical={horizontal} horizontal={!horizontal} />
        {horizontal ? <><XAxis type="number" allowDecimals={false} {...axis} /><YAxis type="category" dataKey={xKey} width={110} {...axis} /></>
          : <><XAxis dataKey={xKey} {...axis} /><YAxis allowDecimals={false} {...axis} /></>}
        <Tooltip {...tooltipStyle} />
        <Bar dataKey={yKey} radius={horizontal ? [0, 6, 6, 0] : [6, 6, 0, 0]} maxBarSize={36}>
          {data.map((_, i) => <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
