import Link from "next/link";
import { ArrowRight, BarChart3, CheckSquare, Plus, Users } from "lucide-react";
import {
  AuthenticityPanel,
  type AuthenticityRowPayload,
  type AuthenticitySummaryPayload,
} from "@/components/dashboard/AuthenticityPanel";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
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

interface AgencyDashboardPayload {
  generated_at: string;
  is_demo_data?: boolean;
  authenticity_summary?: AuthenticitySummaryPayload | null;
  authenticity_rows?: AuthenticityRowPayload[];
  verification_status: string;
  metrics: DashboardMetricItem[];
  pending_applications_queue: Array<{
    id: string;
    campaign_title: string;
    applied_at: string;
  }>;
  pending_submissions_queue: Array<{
    id: string;
    campaign_title: string;
    platform: string;
    current_version_number: number;
    status: string;
    submitted_at: string;
  }>;
  campaign_overview: Array<{
    id: string;
    title: string;
    platform: string;
    status: string;
    applications: number;
    accepted_creators: number;
    max_creator_slots: number;
    approved_submissions: number;
    current_views: number | null;
  }>;
}

export default async function AgencyDashboardPage() {
  await requireServerUser(["agency"]);
  const data = await serverApiGet<AgencyDashboardPayload>("/agency/dashboard");

  return (
    <WorkspaceShell
      workspaceLabel="Agency Workspace"
      title="Dashboard"
      navItems={AGENCY_NAV}
      activePath="/agency/dashboard"
    >
      {!data ? (
        <ErrorState
          title="Dashboard metrics unavailable"
          description="Unable to load organization metrics from the backend API."
        />
      ) : (
        <div className="space-y-6">
          {/* Verification status banner */}
          {data.verification_status !== "verified" ? (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-warning/40 bg-warning-subtle p-4 text-sm text-ink"
            >
              <div>
                <p className="font-semibold">
                  Organization verification status: {data.verification_status}
                </p>
                <p className="mt-0.5 text-xs text-muted">
                  You can create and save draft campaigns now. Publishing campaigns and accepting creators require completed organization verification.
                </p>
              </div>
              <Link href="/agency/organization" className="text-xs font-medium text-accent hover:underline">
                Review organization profile
              </Link>
            </div>
          ) : null}

          {/* Quick Actions */}
          <section
            aria-label="Quick actions"
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4"
          >
            <StatusIndicator
              label={`Agency: ${data.verification_status}`}
              tone={data.verification_status === "verified" ? "success" : "warning"}
            />
            <div className="flex flex-wrap gap-2">
              <Link
                href="/agency/campaigns/new"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-accent bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
              >
                <Plus className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                New campaign
              </Link>
              <Link
                href="/agency/applications"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <Users className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Applications
              </Link>
              <Link
                href="/agency/submissions"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <CheckSquare className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Submissions
              </Link>
              <Link
                href="/agency/analytics"
                className="inline-flex min-h-[36px] items-center gap-1.5 rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                <BarChart3 className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
                Analytics
              </Link>
            </div>
          </section>

          {/* KPI Strip */}
          <section aria-labelledby="agency-kpis" className="space-y-3">
            <h2 id="agency-kpis" className="text-sm font-semibold text-ink">
              Operations and performance summary
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {data.metrics.map((m) => (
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

          <AuthenticityPanel
            isDemoData={data.is_demo_data}
            summary={data.authenticity_summary}
            rows={data.authenticity_rows}
          />

          {/* Needs Your Attention Queues */}
          <section className="grid gap-4 lg:grid-cols-2">
            <div className="space-y-3 rounded-card border border-border bg-surface p-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-ink">
                  Pending applications ({data.pending_applications_queue.length})
                </h2>
                <Link href="/agency/applications" className="text-xs font-medium text-accent hover:underline">
                  View all
                </Link>
              </div>
              {data.pending_applications_queue.length === 0 ? (
                <p className="text-sm text-muted">No pending creator applications waiting for decision.</p>
              ) : (
                <ul className="space-y-2">
                  {data.pending_applications_queue.map((a) => (
                    <li
                      key={a.id}
                      className="flex items-center justify-between gap-2 rounded-control border border-border bg-canvas px-3 py-2 text-sm"
                    >
                      <div>
                        <p className="font-medium text-ink">{a.campaign_title}</p>
                        <p className="text-xs text-muted tabular-nums">Applied {a.applied_at.slice(0, 10)}</p>
                      </div>
                      <Link
                        href={`/agency/applications/${a.id}`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                      >
                        Review
                        <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="space-y-3 rounded-card border border-border bg-surface p-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-ink">
                  Submissions awaiting review ({data.pending_submissions_queue.length})
                </h2>
                <Link href="/agency/submissions" className="text-xs font-medium text-accent hover:underline">
                  View all
                </Link>
              </div>
              {data.pending_submissions_queue.length === 0 ? (
                <p className="text-sm text-muted">No submitted videos waiting for review.</p>
              ) : (
                <ul className="space-y-2">
                  {data.pending_submissions_queue.map((s) => (
                    <li
                      key={s.id}
                      className="flex items-center justify-between gap-2 rounded-control border border-border bg-canvas px-3 py-2 text-sm"
                    >
                      <div>
                        <p className="font-medium text-ink">{s.campaign_title}</p>
                        <p className="text-xs uppercase text-muted">
                          {s.platform} / v{s.current_version_number}
                        </p>
                      </div>
                      <Link
                        href={`/agency/submissions/${s.id}`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
                      >
                        Review
                        <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* Campaign Overview Table */}
          <section aria-labelledby="campaign-overview" className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 id="campaign-overview" className="text-sm font-semibold text-ink">
                Campaign overview
              </h2>
              <Link href="/agency/campaigns" className="text-xs font-medium text-accent hover:underline">
                Manage campaigns
              </Link>
            </div>
            {data.campaign_overview.length === 0 ? (
              <EmptyState
                title="No campaigns created yet"
                description="Create your first draft campaign to start receiving creator applications once verified."
              />
            ) : (
              <div tabIndex={0} role="region" aria-labelledby="campaign-overview" className="slash-table-wrapper">
                <table className="slash-table text-sm">
                  <thead>
                    <tr>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Campaign
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Status
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Applications
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Slots filled
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Approved videos
                      </th>
                      <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                        Current views
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.campaign_overview.map((c) => (
                      <tr key={c.id}>
                        <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                          <Link href={`/agency/campaigns/${c.id}`} className="text-accent hover:underline">
                            {c.title}
                          </Link>
                        </th>
                        <td data-label="Status" className="border-b border-border px-4 py-3">
                          <StatusIndicator
                            label={c.status}
                            tone={c.status === "published" || c.status === "active" ? "success" : "neutral"}
                          />
                        </td>
                        <td data-label="Applications" className="border-b border-border px-4 py-3 tabular-nums">
                          {c.applications}
                        </td>
                        <td data-label="Slots filled" className="border-b border-border px-4 py-3 tabular-nums">
                          {c.accepted_creators} / {c.max_creator_slots}
                        </td>
                        <td data-label="Approved videos" className="border-b border-border px-4 py-3 tabular-nums">
                          {c.approved_submissions}
                        </td>
                        <td data-label="Current views" className="border-b border-border px-4 py-3 tabular-nums text-muted">
                          {c.current_views !== null ? c.current_views : "Unavailable"}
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
