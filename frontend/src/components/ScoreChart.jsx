// src/components/ScoreChart.jsx
import {
  AreaChart, Area, XAxis, YAxis, Tooltip,
  ResponsiveContainer, ReferenceLine,
} from "recharts";

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const val = payload[0].value;
  return (
    <div style={{
      background: "var(--bg-2)",
      border: "1px solid var(--border-hi)",
      borderRadius: 3,
      padding: "6px 10px",
      fontSize: 11,
      color: "var(--text-0)",
    }}>
      {(val * 100).toFixed(0)}%
    </div>
  );
};

export default function ScoreChart({ data = [] }) {
  if (!data.length) {
    return (
      <div style={{ height: 100, display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-2)", fontSize: 11 }}>
        Waiting for data…
      </div>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={110}>
      <AreaChart data={data} margin={{ top: 4, right: 0, bottom: 0, left: -24 }}>
        <defs>
          <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%"  stopColor="var(--accent)" stopOpacity={0.25} />
            <stop offset="95%" stopColor="var(--accent)" stopOpacity={0.02} />
          </linearGradient>
        </defs>

        <XAxis dataKey="t" hide />
        <YAxis domain={[0, 1]} tickCount={3} tickFormatter={(v) => `${v * 100}%`} />

        <ReferenceLine y={0.65} stroke="var(--warn)" strokeDasharray="4 4" strokeOpacity={0.4} />
        <ReferenceLine y={0.40} stroke="var(--crit)" strokeDasharray="4 4" strokeOpacity={0.4} />

        <Tooltip content={<CustomTooltip />} />

        <Area
          type="monotone"
          dataKey="score"
          stroke="var(--accent)"
          strokeWidth={1.5}
          fill="url(#scoreGrad)"
          isAnimationActive={false}
          dot={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}