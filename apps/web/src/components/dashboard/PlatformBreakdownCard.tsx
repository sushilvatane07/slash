export interface PlatformBreakdownItem {
  platform: string;
  submissions: number;
  eligible_submissions: number;
  views: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
}

const PLATFORM_LABELS: Record<string, string> = {
  youtube: "YouTube",
  instagram: "Instagram Reels",
  tiktok: "TikTok",
};

function fmtCount(val: number | null): string {
  return val === null ? "No data" : Math.round(val).toLocaleString("en-US");
}

export function PlatformBreakdownCard({
  items,
}: {
  items?: PlatformBreakdownItem[];
}) {
  const safeItems = items ?? [];
  const totalViews = safeItems.reduce((sum, item) => sum + (item.views ?? 0), 0);

  return (
    <div className="flex h-full flex-col rounded-card border border-border bg-surface p-5">
      <h3 className="text-sm font-semibold text-ink">Performance by platform</h3>
      <p className="mt-0.5 text-xs text-muted">
        Latest valid snapshot per video grouped by platform.
      </p>

      {safeItems.length === 0 ? (
        <p className="mt-8 text-sm text-muted">No platform submissions tracked yet.</p>
      ) : (
        <ul className="mt-5 space-y-4">
          {safeItems.map((item) => {
            const views = item.views ?? 0;
            const sharePct = totalViews > 0 ? Math.round((views / totalViews) * 100) : 0;
            return (
              <li key={item.platform} className="space-y-1.5">
                <div className="flex items-baseline justify-between gap-2 text-sm">
                  <span className="font-medium text-ink">
                    {PLATFORM_LABELS[item.platform] ?? item.platform}
                  </span>
                  <span className="text-xs font-medium text-ink tabular-nums">
                    {fmtCount(item.views)} views
                    {totalViews > 0 ? (
                      <span className="ml-1 font-normal text-muted">({sharePct}%)</span>
                    ) : null}
                  </span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-sm bg-canvas">
                  <div
                    className="h-full bg-accent"
                    style={{ width: `${totalViews > 0 ? Math.max(sharePct, 2) : 0}%` }}
                  />
                </div>
                <div className="flex flex-wrap justify-between gap-2 text-xs text-muted tabular-nums">
                  <span>
                    {item.submissions} video{item.submissions === 1 ? "" : "s"} ({item.eligible_submissions} eligible)
                  </span>
                  <span>
                    Likes {fmtCount(item.likes)} / Comments {fmtCount(item.comments)} / Shares {fmtCount(item.shares)}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
