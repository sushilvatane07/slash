import Link from "next/link";
import { cookies } from "next/headers";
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
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { ErrorState } from "@/components/ui/DataStates";
import { API_BASE_URL } from "@/lib/api-client";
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

interface AdminDashboardPayload {
  metrics: DashboardMetricItem[];
  is_demo_data?: boolean;
  monthly_trend?: MonthlyTrendPoint[];
  platform_breakdown?: PlatformBreakdownItem[];
  authenticity_summary?: (AuthenticitySummaryPayload & {
    tracked_campaigns?: number;
    tracked_submissions?: number;
  }) | null;
  authenticity_rows?: AuthenticityRowPayload[];
  integrations?: Record<string, string>;
}

function fmtNum(val: number | null | undefined): string {
  if (val === null || val === undefined) return "No data";
  return Math.round(val).toLocaleString("en-US");
}

function fmtMoney(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "Pending";
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(val);
}

export default async function AdminDashboardPage() {
  await requireServerUser(["admin"]);
  const cookieStore = await cookies();
  const cookieName = process.env.SESSION_COOKIE_NAME ?? "slash_session";
  const token = cookieStore.get(cookieName)?.value;

  let payload: AdminDashboardPayload | null = null;
  if (token) {
    try {
      const res = await fetch(`${API_BASE_URL}/admin/dashboard`, {
        headers: { Cookie: `${cookieName}=${token}` },
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (res.ok) {
        payload = (await res.json()) as AdminDashboardPayload;
      }
    } catch {
      payload = null;
    }
  }

  const byKey = new Map((payload?.metrics ?? []).map((m) => [m.key, m]));
  const summary = payload?.authenticity_summary ?? null;
  const currency = summary?.currency ?? "USD";

  return (
    <WorkspaceShell
      workspaceLabel="Administration"
      title="Dashboard"
      navItems={ADMIN_NAV}
      activePath="/admin/dashboard"
    >
      {!payload ? (
        <ErrorState
          title="Admin metrics unavailable"
          description="Unable to load platform health metrics from the backend API."
        />
      ) : (
        <div className="space-y-6">
          {payload.is_demo_data ? <DemoDataBanner /> : null}

          {/* Quick Actions Bar */}
          <section
            aria-label="Admin queues"
            className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface px-4 py-3"
          >
            <p className="text-xs text-muted">
              Platform oversight, agency verification, and Gold authenticity monitoring.
            </p>
            <div className="flex flex-wrap gap-2">
              <Link
                href="/admin/agencies"
                className="inline-flex min-h-[36px] items-center rounded-control border border-accent bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Verify agencies ({fmtNum(byKey.get("agency_verification_queue")?.value)})
              </Link>
              <Link
                href="/admin/reports"
                className="inline-flex min-h-[36px] items-center rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                Abuse reports ({fmtNum(byKey.get("open_abuse_reports")?.value)})
              </Link>
              <Link
                href="/admin/audit-logs"
                className="inline-flex min-h-[36px] items-center rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                Audit logs
              </Link>
            </div>
          </section>

          {/* 4 Scannable Headline Cards */}
          <section aria-label="Platform overview" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Agencies awaiting review</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtNum(byKey.get("agency_verification_queue")?.value)}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                {fmtNum(byKey.get("active_users")?.value)} active accounts
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Platform tracked views</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtNum(summary?.latest_views)}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                {summary
                  ? `${summary.tracked_campaigns ?? 0} campaigns / ${summary.tracked_submissions ?? 0} videos`
                  : "No Gold snapshots yet"}
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Eligible vs held payouts</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtMoney(summary?.eligible_amount, currency)}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                On hold: {fmtMoney(summary?.on_hold_amount, currency)}
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-5">
              <p className="text-xs font-medium text-muted">Risk & moderation queue</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtNum(byKey.get("open_abuse_reports")?.value)}
              </p>
              <p className="mt-1 text-xs text-muted tabular-nums">
                {fmtNum(byKey.get("failed_outbox_events")?.value)} failed outbox events
              </p>
            </div>
          </section>

          {/* 4-Month Trend + Platform Mix */}
          <section className="grid gap-4 lg:grid-cols-2">
            <ViewsTrendChart points={payload.monthly_trend} isDemoData={payload.is_demo_data} />
            <PlatformBreakdownCard items={payload.platform_breakdown} />
          </section>

          {/* Authenticity Gate Balance Breakdown */}
          {summary ? <BalanceGateStrip summary={summary} /> : null}

          {/* 5-Check Submission Authenticity Table */}
          <AuthenticityTable
            rows={payload.authenticity_rows}
            title="Platform submission authenticity checks"
          />

          {/* Compact System & Queue Counters */}
          <section aria-label="System counters" className="rounded-card border border-border bg-surface p-4">
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              {payload.metrics.map((m) => (
                <div key={m.key}>
                  <dt className="text-xs text-muted">{m.label}</dt>
                  <dd className="mt-0.5 text-base font-semibold text-ink tabular-nums">
                    {fmtNum(m.value)}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        </div>
      )}
    </WorkspaceShell>
  );
}
