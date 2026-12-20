import Link from "next/link";
import { ArrowRight, ExternalLink, FileVideo, Search, Share2 } from "lucide-react";
import {
  AuthenticityPanel,
  type AuthenticityRowPayload,
  type AuthenticitySummaryPayload,
} from "@/components/dashboard/AuthenticityPanel";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { EmptyState, ErrorState, MetricCard } from "@/components/ui/DataStates";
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

const PRIMARY_KEYS = new Set([
  "approved_video_views",
  "estimated_view_earnings",
  "total_submissions",
  "approved_submissions",
]);

export default async function CreatorDashboardPage() {
  await requireServerUser(["creator"]);
  const data = await serverApiGet<CreatorDashboardPayload>("/creator/dashboard");

  const primaryMetrics = data?.metrics.filter((m) => PRIMARY_KEYS.has(m.key)) ?? [];
  const secondaryMetrics = data?.metrics.filter((m) => !PRIMARY_KEYS.has(m.key)) ?? [];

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
          {/* Quick Actions */}
          <section
            aria-label="Quick actions"
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4"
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
                Submit deliverable
              </Link>
              <Link
                href="/creator/social-accounts"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <Share2 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Social accounts
              </Link>
            </div>
          </section>

          {/* Primary Creator KPIs */}
          <section aria-labelledby="creator-primary-kpis" className="space-y-3">
            <h2 id="creator-primary-kpis" className="text-sm font-semibold text-ink">
              Performance and deliverables
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {primaryMetrics.map((m) => (
                <MetricCard
                  key={m.key}
                  label={m.label}
                  value={m.value}
                  source={m.data_source}
                  freshness={m.freshness.slice(0, 19).replace("T", " ") + " UTC"}
                  unavailableReason={m.unavailable_reason ?? "Data unavailable"}
                />
              ))}
            </div>
          </section>

          <AuthenticityPanel
            isDemoData={data.is_demo_data}
            summary={data.authenticity_summary}
            rows={data.authenticity_rows}
          />

          {/* Action Queue: Revisions Requested */}
          {data.action_required_revisions.length > 0 ? (
            <section
              aria-labelledby="revisions-needed"
              className="space-y-3 rounded-card border border-warning/40 bg-warning-subtle p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <h2 id="revisions-needed" className="text-sm font-semibold text-ink">
                  Action required: revision requests ({data.action_required_revisions.length})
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

          {/* Secondary Pipeline Metrics */}
          <section aria-labelledby="creator-pipeline-kpis" className="space-y-3">
            <h2 id="creator-pipeline-kpis" className="text-sm font-semibold text-ink">
              Campaign pipeline
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {secondaryMetrics.map((m) => (
                <MetricCard
                  key={m.key}
                  label={m.label}
                  value={m.value !== null && m.key.endsWith("_pct") ? `${m.value}%` : m.value}
                  source={m.data_source}
                  freshness={m.freshness.slice(0, 19).replace("T", " ") + " UTC"}
                  unavailableReason={m.unavailable_reason ?? "Data unavailable"}
                />
              ))}
            </div>
          </section>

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
                            label={s.status}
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
        </div>
      )}
    </WorkspaceShell>
  );
}
