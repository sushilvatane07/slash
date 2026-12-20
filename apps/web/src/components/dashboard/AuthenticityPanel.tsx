import { AlertTriangle, Check, CheckCircle2, Clock, ShieldAlert, X } from "lucide-react";
import { StatusIndicator } from "@/components/ui/StatusIndicator";

export interface AuthenticitySummaryPayload {
  eligible_submissions: number;
  pending_submissions: number;
  on_hold_submissions: number;
  latest_views: number | null;
  latest_likes: number | null;
  latest_comments: number | null;
  latest_shares: number | null;
  engagement_rate_pct?: number | null;
  currency: string;
  estimated_amount: number | null;
  on_hold_amount: number | null;
  eligible_amount: number | null;
  calculated_at: string;
}

export interface AuthenticityRowPayload {
  submission_id: string;
  campaign_title: string;
  platform: string;
  data_mode: string;
  authenticity_status: "eligible" | "pending_verification" | "on_hold" | string;
  checks: {
    submission_approved: boolean;
    ownership_verified: boolean;
    trusted_metric_source: boolean;
    account_and_campaign_clean: boolean;
    anomaly_clear: boolean;
  };
  hold_reasons: string[];
  latest_views: number | null;
  latest_likes: number | null;
  latest_comments: number | null;
  latest_shares: number | null;
  engagement_rate_pct: number | null;
  views_growth_pct: number | null;
  currency: string;
  gross_estimated_amount: number | null;
  eligible_amount: number | null;
  verification_source: string;
  snapshot_freshness_at: string | null;
}

const HOLD_REASON_LABELS: Record<string, string> = {
  suspicious_view_spike_flat_engagement: "View spike without matching likes or comments",
  high_views_zero_engagement: "High views with zero likes or comments",
  stale_metric_snapshot: "Metrics older than 14 days (needs refresh)",
  open_abuse_report: "Open review report on this submission",
  creator_banned_by_agency: "Creator banned by agency",
  creator_removed_from_campaign: "Creator removed from campaign",
  creator_account_not_active: "Creator account inactive",
  campaign_paused_or_archived: "Campaign paused or archived",
  agency_suspended_or_rejected: "Agency suspended or unverified",
  duplicate_video_url: "Duplicate video URL submitted elsewhere",
};

const SOURCE_LABELS: Record<string, string> = {
  api_verified: "Official API",
  admin_verified: "Admin verified",
  demo_only: "Demo sandbox",
  creator_reported: "Self-reported",
  unavailable: "No metrics yet",
};

function fmtCount(val: number | null): string {
  return val === null ? "No data" : Math.round(val).toLocaleString("en-US");
}

function fmtMoney(val: number | null, currency: string): string {
  if (val === null) return "Not set";
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 2,
    }).format(val);
  } catch {
    return `${currency} ${val.toFixed(2)}`;
  }
}

function CheckBadge({ label, ok }: { label: string; ok: boolean }) {
  return (
    <span
      className={
        ok
          ? "inline-flex items-center gap-1 rounded-sm bg-success-subtle px-1.5 py-0.5 text-[11px] font-medium text-success"
          : "inline-flex items-center gap-1 rounded-sm bg-danger-subtle px-1.5 py-0.5 text-[11px] font-medium text-danger"
      }
    >
      {ok ? (
        <Check className="h-3 w-3" strokeWidth={2.25} aria-hidden="true" />
      ) : (
        <X className="h-3 w-3" strokeWidth={2.25} aria-hidden="true" />
      )}
      {label}
    </span>
  );
}

export function DemoDataBanner() {
  return (
    <div
      role="status"
      className="flex items-start gap-3 rounded-card border border-warning/40 bg-warning-subtle px-4 py-3 text-sm text-ink"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" strokeWidth={1.75} aria-hidden="true" />
      <div>
        <p className="font-semibold">Demo sandbox mode (demo_only)</p>
        <p className="mt-0.5 text-xs text-muted">
          Displaying 4 months of isolated sandbox analytics to preview trends, engagement, and balance authenticity checks. Real production balances stay completely separate.
        </p>
      </div>
    </div>
  );
}

export function BalanceGateStrip({
  summary,
}: {
  summary: AuthenticitySummaryPayload;
}) {
  const totalSubs = Math.max(
    summary.eligible_submissions + summary.pending_submissions + summary.on_hold_submissions,
    1,
  );
  const eligPct = (summary.eligible_submissions / totalSubs) * 100;
  const pendPct = (summary.pending_submissions / totalSubs) * 100;
  const holdPct = (summary.on_hold_submissions / totalSubs) * 100;
  const pendingAmount =
    summary.estimated_amount !== null
      ? Math.max(
          0,
          summary.estimated_amount - (summary.eligible_amount ?? 0) - (summary.on_hold_amount ?? 0),
        )
      : null;

  return (
    <section
      aria-labelledby="balance-gate-title"
      className="rounded-card border border-border bg-surface p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 id="balance-gate-title" className="text-sm font-semibold text-ink">
            How payouts unlock (authenticity gate)
          </h3>
          <p className="mt-0.5 text-xs text-muted">
            Money only moves to Eligible after all 5 checks pass. SLASH v1 tracks eligibility; agencies pay outside SLASH.
          </p>
        </div>
        <p className="text-xs text-muted tabular-nums">
          Total estimated: {fmtMoney(summary.estimated_amount, summary.currency)}
        </p>
      </div>

      {/* Flat segmented status bar */}
      <div className="mt-4 flex h-2.5 w-full overflow-hidden rounded-sm bg-canvas" aria-hidden="true">
        {eligPct > 0 ? <div className="h-full bg-success" style={{ width: `${eligPct}%` }} /> : null}
        {pendPct > 0 ? <div className="h-full bg-warning" style={{ width: `${pendPct}%` }} /> : null}
        {holdPct > 0 ? <div className="h-full bg-danger" style={{ width: `${holdPct}%` }} /> : null}
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-control border border-border bg-canvas/50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-success">
            <CheckCircle2 className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            Eligible (all 5 passed)
          </p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {fmtMoney(summary.eligible_amount, summary.currency)}
          </p>
          <p className="text-xs text-muted">
            {summary.eligible_submissions} submission{summary.eligible_submissions === 1 ? "" : "s"}
          </p>
        </div>

        <div className="rounded-control border border-border bg-canvas/50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-warning">
            <Clock className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            Pending checks
          </p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {fmtMoney(pendingAmount, summary.currency)}
          </p>
          <p className="text-xs text-muted">
            {summary.pending_submissions} awaiting approval, owner, or data
          </p>
        </div>

        <div className="rounded-control border border-border bg-canvas/50 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-danger">
            <ShieldAlert className="h-3.5 w-3.5" strokeWidth={1.75} aria-hidden="true" />
            On hold (flagged)
          </p>
          <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
            {fmtMoney(summary.on_hold_amount, summary.currency)}
          </p>
          <p className="text-xs text-muted">
            {summary.on_hold_submissions} paused for manual review
          </p>
        </div>
      </div>
    </section>
  );
}

export function AuthenticityTable({
  rows,
  title = "Submission authenticity checks",
}: {
  rows?: AuthenticityRowPayload[];
  title?: string;
}) {
  if (!rows || rows.length === 0) {
    return null;
  }

  return (
    <section aria-labelledby="auth-table-title" className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="auth-table-title" className="text-sm font-semibold text-ink">
          {title}
        </h3>
        <p className="text-xs text-muted">
          Every check must pass before balance becomes eligible.
        </p>
      </div>
      <div tabIndex={0} role="region" aria-labelledby="auth-table-title" className="slash-table-wrapper">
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
                5 authenticity checks
              </th>
              <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                Views
              </th>
              <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                Engagement
              </th>
              <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                Estimated
              </th>
              <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                Eligible
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.submission_id}>
                <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                  <div>{r.campaign_title}</div>
                  <div className="mt-0.5 text-xs font-normal text-muted">
                    <span className="uppercase">{r.platform}</span>
                    {" / "}
                    {SOURCE_LABELS[r.verification_source] ?? r.verification_source}
                  </div>
                </th>
                <td data-label="Status" className="border-b border-border px-4 py-3">
                  <StatusIndicator
                    label={
                      r.authenticity_status === "eligible"
                        ? "Eligible"
                        : r.authenticity_status === "on_hold"
                          ? "On hold"
                          : "Pending"
                    }
                    tone={
                      r.authenticity_status === "eligible"
                        ? "success"
                        : r.authenticity_status === "on_hold"
                          ? "danger"
                          : "warning"
                    }
                  />
                </td>
                <td data-label="Checks" className="border-b border-border px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    <CheckBadge label="Approved" ok={r.checks.submission_approved} />
                    <CheckBadge label="Owner" ok={r.checks.ownership_verified} />
                    <CheckBadge label="Metrics" ok={r.checks.trusted_metric_source} />
                    <CheckBadge label="Clean" ok={r.checks.account_and_campaign_clean} />
                    <CheckBadge label="Organic" ok={r.checks.anomaly_clear} />
                  </div>
                  {r.hold_reasons.length > 0 ? (
                    <ul className="mt-1.5 space-y-0.5 text-xs text-danger">
                      {r.hold_reasons.map((reason) => (
                        <li key={reason}>{HOLD_REASON_LABELS[reason] ?? reason.replaceAll("_", " ")}</li>
                      ))}
                    </ul>
                  ) : !r.checks.submission_approved ? (
                    <p className="mt-1.5 text-xs text-muted">Waiting for agency approval</p>
                  ) : !r.checks.ownership_verified ? (
                    <p className="mt-1.5 text-xs text-muted">Verify channel bio ownership to unlock</p>
                  ) : !r.checks.trusted_metric_source ? (
                    <p className="mt-1.5 text-xs text-muted">Awaiting verified API metrics</p>
                  ) : null}
                </td>
                <td data-label="Views" className="border-b border-border px-4 py-3 tabular-nums">
                  <div className="font-medium text-ink">{fmtCount(r.latest_views)}</div>
                  {r.views_growth_pct !== null ? (
                    <div
                      className={
                        r.views_growth_pct > 500
                          ? "text-xs text-danger"
                          : r.views_growth_pct >= 0
                            ? "text-xs text-success"
                            : "text-xs text-muted"
                      }
                    >
                      {r.views_growth_pct >= 0 ? "+" : ""}
                      {r.views_growth_pct.toFixed(0)}% recent
                    </div>
                  ) : null}
                </td>
                <td data-label="Engagement" className="border-b border-border px-4 py-3 text-xs tabular-nums">
                  <div className="text-ink">Likes: {fmtCount(r.latest_likes)}</div>
                  <div className="text-muted">
                    Comments: {fmtCount(r.latest_comments)} / Shares: {fmtCount(r.latest_shares)}
                  </div>
                  {r.engagement_rate_pct !== null ? (
                    <div className="text-muted">Rate: {r.engagement_rate_pct.toFixed(2)}%</div>
                  ) : null}
                </td>
                <td data-label="Estimated" className="border-b border-border px-4 py-3 text-xs tabular-nums text-muted">
                  {fmtMoney(r.gross_estimated_amount, r.currency)}
                </td>
                <td data-label="Eligible" className="border-b border-border px-4 py-3 text-sm font-semibold tabular-nums text-ink">
                  {r.eligible_amount !== null ? (
                    fmtMoney(r.eligible_amount, r.currency)
                  ) : (
                    <span className="text-xs font-normal text-muted">Withheld</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
