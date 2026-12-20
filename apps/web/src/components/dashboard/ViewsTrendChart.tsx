import { BarChart3 } from "lucide-react";

export interface MonthlyTrendPoint {
  month: string;
  label: string;
  views: number;
  tracked_videos: number;
}

function fmtCompact(val: number): string {
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `${(val / 1_000).toFixed(1)}K`;
  return Math.round(val).toString();
}

export function ViewsTrendChart({
  points,
  isDemoData,
}: {
  points?: MonthlyTrendPoint[];
  isDemoData?: boolean;
}) {
  const safePoints = points ?? [];

  if (safePoints.length === 0) {
    return (
      <div className="flex h-full flex-col justify-between rounded-card border border-border bg-surface p-5">
        <div>
          <h3 className="text-sm font-semibold text-ink">Monthly views trend</h3>
          <p className="mt-1 text-xs text-muted">
            Tracks the latest valid snapshot per video each month.
          </p>
        </div>
        <div className="flex flex-1 flex-col items-center justify-center py-10 text-center">
          <BarChart3 className="h-5 w-5 text-muted" strokeWidth={1.75} aria-hidden="true" />
          <p className="mt-2 text-sm text-muted">No monthly snapshot history recorded yet.</p>
        </div>
      </div>
    );
  }

  const maxVal = Math.max(...safePoints.map((p) => p.views), 1);
  const firstVal = safePoints[0]?.views ?? 0;
  const lastVal = safePoints[safePoints.length - 1]?.views ?? 0;
  const deltaPct = firstVal > 0 ? ((lastVal - firstVal) / firstVal) * 100 : null;

  const chartWidth = 480;
  const chartHeight = 168;
  const topPad = 24;
  const bottomPad = 28;
  const usableHeight = chartHeight - topPad - bottomPad;
  const slotWidth = chartWidth / safePoints.length;
  const barWidth = Math.min(54, slotWidth * 0.56);

  return (
    <div className="flex h-full flex-col rounded-card border border-border bg-surface p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-ink">
            Monthly views trend
            {isDemoData ? (
              <span className="ml-2 text-xs font-normal text-warning">(demo_only)</span>
            ) : null}
          </h3>
          <p className="mt-0.5 text-xs text-muted">
            Latest valid snapshot per video each month.
          </p>
        </div>
        {deltaPct !== null && safePoints.length > 1 && safePoints[0] ? (
          <p className="text-xs font-medium text-ink tabular-nums">
            {deltaPct >= 0 ? "+" : ""}
            {deltaPct.toFixed(0)}% vs {safePoints[0].label}
          </p>
        ) : null}
      </div>

      <div className="mt-4 flex-1">
        <svg
          viewBox={`0 0 ${chartWidth} ${chartHeight}`}
          className="h-auto w-full"
          role="img"
          aria-label="Bar chart of monthly views from recorded snapshots"
        >
          <title>Monthly views trend</title>
          {[0.25, 0.5, 0.75, 1].map((ratio) => {
            const y = topPad + usableHeight * (1 - ratio);
            return (
              <line
                key={ratio}
                x1={8}
                x2={chartWidth - 8}
                y1={y}
                y2={y}
                stroke="#dce1e3"
                strokeWidth="1"
              />
            );
          })}
          <line
            x1={8}
            x2={chartWidth - 8}
            y1={topPad + usableHeight}
            y2={topPad + usableHeight}
            stroke="#bfc7cb"
            strokeWidth="1"
          />
          {safePoints.map((pt, idx) => {
            const barH = Math.max(4, (pt.views / maxVal) * usableHeight);
            const x = idx * slotWidth + (slotWidth - barWidth) / 2;
            const y = topPad + usableHeight - barH;
            const isLatest = idx === safePoints.length - 1;
            return (
              <g key={pt.month}>
                <rect
                  x={x}
                  y={y}
                  width={barWidth}
                  height={barH}
                  rx="3"
                  fill={isLatest ? "#315d73" : "#7c99a8"}
                />
                <text
                  x={x + barWidth / 2}
                  y={y - 6}
                  textAnchor="middle"
                  fontSize="11"
                  fontWeight={isLatest ? "600" : "500"}
                  fill="#171b1f"
                >
                  {fmtCompact(pt.views)}
                </text>
                <text
                  x={x + barWidth / 2}
                  y={chartHeight - 8}
                  textAnchor="middle"
                  fontSize="11"
                  fill="#5b656c"
                >
                  {pt.label.split(" ")[0]}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
