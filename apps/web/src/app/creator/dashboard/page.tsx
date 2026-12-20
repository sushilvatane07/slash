import Link from "next/link";
import { ArrowRight, ExternalLink, FileVideo, Search, Share2 } from "lucide-react";
import {
  AuthenticityTable,
  BalanceGateStrip,
  DemoDataBanner,
  type AuthenticityRowPayload,
  type AuthenticitySummaryPayload,
} from "@/components/dashboard/AuthenticityPanel";
import {
  PlatformBreakdownCard,
  type PlatformBreakdownItem,
} from "@/components/dashboard/PlatformBreakdownCard";
import {
  ViewsTrendChart,
  type MonthlyTrendPoint,
} from "@/components/dashboard/ViewsTrendChart";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { EmptyState, ErrorState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface DashboardMetricItem {
  key: string;
  label: string;
  value: number | null;
  calculation: string;
  data_source: string;
  freshness: string;
  unavailable_reason: string | null;
}

interface CreatorDashboardPayload {
  generated_at: string;
  is_demo_data?: boolean;
  monthly_trend?: MonthlyTrendPoint[];
  platform_breakdown?: PlatformBreakdownItem[];
  authenticity_summary?: AuthenticitySummaryPayload | null;
  authenticity_rows?: AuthenticityRowPayload[];
  payments_notice: string;
  metrics: DashboardMetricItem[];
  action_required_revisions: Array<{
    id: string;
    campaign_title: string;
    platform: string;
    current_version_number: number;
    updated_at: string;
  }>;
  recent_submissions: Array<{
    id: string;
    campaign_title: string;
    platform: string;
    current_version_number: number;
    status: string;
    updated_at: string;
  }>;
}

function fmtNum(val: number | null | undefined): string {
  if (val === null || val === undefined) return "No data";
  return Math.round(val).toLocaleString("en-US");
}

function fmtMoney(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "Pending";
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(val);
}

export default async function CreatorDashboardPage() {
  await requireServerUser(["creator"]);
  const data = await serverApiGet<CreatorDashboardPayload>("/creator/dashboard");

  const byKey = new Map((data?.metrics ?? []).map((m) => [m.key, m]));
  const summary = data?.authenticity_summary ?? null;
  const currency = summary?.currency ?? "USD";

  const secondaryKeys = [
    "active_participation",
    "revision_requests",
    "submissions_awaiting_review",
    "applications_submitted",
    "pending_applications",
    "accepted_campaigns",
    "acceptance_rate_pct",
  ];

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Dashboard"
      navItems={CREATOR_NAV}
      activePath="/creator/dashboard"
    >
      {!data ? (
        <ErrorState
          title="Dashboard metrics unavailable"
          description="Unable to load live metrics from the backend API."
        />
      ) : (
        <div className="space-y-6">
          {data.is_demo_data ? <DemoDataBanner /> : null}

          {/* Quick Actions Bar */}
          <section
            aria-label="Quick actions"
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface px-4 py-3"
          >
            <p className="max-w-xl text-xs text-muted">{data.payments_notice}</p>
            <div className="flex flex-wrap gap-2">
              <Link
                href="/campaigns"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-accent bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
              >
                <Search className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Browse campaigns
              </Link>
              <Link
                href="/creator/active-campaigns"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <FileVideo className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Submit video
              </Link>
              <Link
                href="/creator/social-accounts"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <Share2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Verify accounts
              </Link>
            </div>
          </section>

          {/* 4 Scannable Headline Cards */}
          <section aria-label="Creator overview" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Eligible balance</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtMoney(summary?.eligible_amount ?? byKey.get("estimated_view_earnings")?.value, currency)}
              </p>
              <p className="mt-1 text-xs text-muted">
                {summary
                  ? `${summary.eligible_submissions} verified submission${summary.eligible_submissions === 1 ? "" : "s"}`
                  : "Unlocks after all 5 checks pass"}
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Total views</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtNum(summary?.latest_views ?? byKey.get("approved_video_views")?.value)}
              </p>
              <p className="mt-1 text-xs text-muted">Latest valid snapshot per video</p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Total engagement</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {summary &&
                (summary.latest_likes !== null ||
                  summary.latest_comments !== null ||
                  summary.latest_shares !== null)
                  ? fmtNum(
                      (summary.latest_likes ?? 0) +
                        (summary.latest_comments ?? 0) +
                        (summary.latest_shares ?? 0),
                    )
                  : "No data"}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                Likes {fmtNum(summary?.latest_likes)} / Comments {fmtNum(summary?.latest_comments)}
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Approved submissions</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtNum(byKey.get("approved_submissions")?.value)}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                Of {fmtNum(byKey.get("total_submissions")?.value)} submitted videos
              </p>
            </div>
          </section>

          {/* 4-Month Trend + Platform Mix */}
          <section className="grid gap-4 lg:grid-cols-2">
            <ViewsTrendChart points={data.monthly_trend} isDemoData={data.is_demo_data} />
            <PlatformBreakdownCard items={data.platform_breakdown} />
          </section>

          {/* Authenticity Gate Balance Breakdown */}
          {summary ? <BalanceGateStrip summary={summary} /> : null}

          {/* Action Queue: Revisions Needed */}
          {data.action_required_revisions.length > 0 ? (
            <section
              aria-labelledby="revisions-needed"
              className="space-y-3 rounded-card border border-warning/40 bg-warning-subtle p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 id="revisions-needed" className="text-sm font-semibold text-ink">
                  Action required: {data.action_required_revisions.length} revision request
                  {data.action_required_revisions.length === 1 ? "" : "s"}
                </h2>
                <Link href="/creator/submissions" className="text-xs font-medium text-accent hover:underline">
                  View all submissions
                </Link>
              </div>
              <ul className="space-y-2">
                {data.action_required_revisions.map((item) => (
                  <li
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-control border border-border bg-surface px-3 py-2 text-sm"
                  >
                    <div>
                      <p className="font-medium text-ink">{item.campaign_title}</p>
                      <p className="text-xs uppercase text-muted">
                        {item.platform} / v{item.current_version_number}
                      </p>
                    </div>
                    <Link
                      href={`/creator/submissions/${item.id}`}
                      className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                    >
                      Resubmit version
                      <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {/* 5-Check Submission Authenticity Table */}
          <AuthenticityTable rows={data.authenticity_rows} title="Your submission authenticity checks" />

          {/* Recent Submissions */}
          <section aria-labelledby="recent-subs" className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 id="recent-subs" className="text-sm font-semibold text-ink">
                Recent submissions
              </h2>
              <Link href="/creator/submissions" className="text-xs font-medium text-accent hover:underline">
                View all
              </Link>
            </div>
            {data.recent_submissions.length === 0 ? (
              <EmptyState
                title="No submissions yet"
                description="Apply to campaigns and submit published YouTube, Instagram Reels, or TikTok URLs after acceptance."
              />
            ) : (
              <div tabIndex={0} role="region" aria-labelledby="recent-subs" className="slash-table-wrapper">
                <table className="slash-table text-sm">
                  <thead>
                    <tr>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Campaign
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Platform
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Version
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Status
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Action
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_submissions.map((s) => (
                      <tr key={s.id}>
                        <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                          {s.campaign_title}
                        </th>
                        <td data-label="Platform" className="border-b border-border px-4 py-3 text-xs uppercase">
                          {s.platform}
                        </td>
                        <td data-label="Version" className="border-b border-border px-4 py-3 tabular-nums">
                          v{s.current_version_number}
                        </td>
                        <td data-label="Status" className="border-b border-border px-4 py-3">
                          <StatusIndicator
                            label={s.status.replaceAll("_", " ")}
                            tone={
                              s.status === "approved"
                                ? "success"
                                : s.status === "changes_requested"
                                  ? "warning"
                                  : "info"
                            }
                          />
                        </td>
                        <td data-label="Action" className="border-b border-border px-4 py-3">
                          <Link
                            href={`/creator/submissions/${s.id}`}
                            className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                          >
                            Open
                            <ExternalLink className="h-3 w-3" strokeWidth={1.75} aria-hidden="true" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {/* Compact Pipeline Counters */}
          <section aria-label="Additional pipeline stats" className="rounded-card border border-border bg-surface p-4">
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-7">
              {secondaryKeys.map((key) => {
                const m = byKey.get(key);
                if (!m) return null;
                const display =
                  m.value === null
                    ? "N/A"
                    : m.key.endsWith("_pct")
                      ? `${m.value}%`
                      : fmtNum(m.value);
                return (
                  <div key={key}>
                    <dt className="text-xs text-muted">{m.label}</dt>
                    <dd className="mt-0.5 text-base font-semibold text-ink tabular-nums">{display}</dd>
                  </div>
                );
              })}
            </dl>
          </section>
        </div>
      )}
    </WorkspaceShell>
  );
}
