import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CountItem, RatingBucket } from "../types";

const tooltipStyle = {
  background: "#141414",
  border: "1px solid #2a2a2a",
  borderRadius: 8,
  color: "#e6e6e6",
  fontSize: 12,
  fontFamily: "JetBrains Mono, monospace",
} as const;

const axisProps = {
  stroke: "#5f5f5f",
  fontSize: 10,
  tickLine: false,
  axisLine: { stroke: "#1e1e1e" },
} as const;

export function RatingHistogram({ data }: { data: RatingBucket[] }) {
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} margin={{ top: 8, right: 4, left: -22, bottom: 0 }}>
        <CartesianGrid strokeDasharray="2 4" stroke="#171717" vertical={false} />
        <XAxis dataKey="rating" {...axisProps} />
        <YAxis allowDecimals={false} {...axisProps} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#ffffff08" }} />
        <Bar dataKey="count" radius={[3, 3, 0, 0]}>
          {data.map((b) => (
            <Cell key={b.rating} fill={b.rating >= 3.5 ? "#4a9dff" : "#c1663f"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function CountBars({
  data,
  color = "#4a9dff",
  height = 200,
}: {
  data: CountItem[];
  color?: string;
  height?: number;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 4, left: -22, bottom: 0 }}>
        <CartesianGrid strokeDasharray="2 4" stroke="#171717" vertical={false} />
        <XAxis dataKey="label" {...axisProps} interval="preserveStartEnd" />
        <YAxis allowDecimals={false} {...axisProps} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#ffffff08" }} />
        <Bar dataKey="count" fill={color} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
