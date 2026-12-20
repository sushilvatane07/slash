import { AlertTriangle, CheckCircle2, Clock, ShieldAlert } from "lucide-react";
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

function fmtCount(val: number | null): string {
  return val === null ? "Unavailable" : Math.round(val).toLocaleString("en-US");
}

function fmtMoney(val: number | null, currency: string): string {
  if (val === null) return "Unavailable";
  try {
    return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(val);
  } catch {
    return `${currency} ${val.toFixed(2)}`;
  }
}

function passedCount(checks: AuthenticityRowPayload["checks"]): number {
  return [
    checks.submission_approved,
    checks.ownership_verified,
    checks.trusted_metric_source,
    checks.account_and_campaign_clean,
    checks.anomaly_clear,
  ].filter(Boolean).length;
}

function formatHoldReason(code: string): string {
  return code.replaceAll("_", " ");
}

export function AuthenticityPanel({
  isDemoData,
  summary,
  rows,
}: {
  isDemoData?: boolean;
  summary?: AuthenticitySummaryPayload | null;
  rows?: AuthenticityRowPayload[];
}) {
  if (!summary && (!rows || rows.length === 0)) {
    return null;
  }

  return (
    <section aria-labelledby="authenticity-gate-heading" className="space-y-4">
      {isDemoData ? (
        <div
          role="status"
          className="flex flex-wrap items-start gap-3 rounded-card border border-warning/50 bg-warning-subtle px-4 py-3 text-sm text-ink"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" strokeWidth={1.75} aria-hidden="true" />
          <div>
            <p className="font-semibold">Demo sandbox data (demo_only)</p>
            <p className="mt-0.5 text-xs text-muted">
              Showing isolated sandbox Gold analytics so you can preview authenticity checks and balances. Production balances remain strictly separate.
            </p>
          </div>
        </div>
      ) : null}

      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="authenticity-gate-heading" className="text-sm font-semibold text-ink">
          Gold analytics and authenticity gate
        </h2>
        {summary ? (
          <p className="text-xs text-muted">
            Calculated {summary.calculated_at.slice(0, 19).replace("T", " ")} UTC
          </p>
        ) : null}
      </div>

      {summary ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-card border border-border bg-surface p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Eligible balance</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtMoney(summary.eligible_amount, summary.currency)}
              </p>
              <p className="mt-1 flex items-center gap-1 text-xs text-muted">
                <CheckCircle2 className="h-3.5 w-3.5 text-success" strokeWidth={1.75} aria-hidden="true" />
                {summary.eligible_submissions} passed all 5 checks
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Estimated (unverified)</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtMoney(summary.estimated_amount, summary.currency)}
              </p>
              <p className="mt-1 flex items-center gap-1 text-xs text-muted">
                <Clock className="h-3.5 w-3.5 text-muted" strokeWidth={1.75} aria-hidden="true" />
                {summary.pending_submissions} pending verification
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">On hold (flagged)</p>
              <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
                {fmtMoney(summary.on_hold_amount, summary.currency)}
              </p>
              <p className="mt-1 flex items-center gap-1 text-xs text-muted">
                <ShieldAlert className="h-3.5 w-3.5 text-danger" strokeWidth={1.75} aria-hidden="true" />
                {summary.on_hold_submissions} held for review
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-4">
              <p className="text-xs font-medium uppercase tracking-wide text-muted">Latest engagement</p>
              <dl className="mt-2 space-y-1 text-xs">
                <div className="flex justify-between gap-2">
                  <dt className="text-muted">Views</dt>
                  <dd className="font-medium text-ink tabular-nums">{fmtCount(summary.latest_views)}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-muted">Likes</dt>
                  <dd className="font-medium text-ink tabular-nums">{fmtCount(summary.latest_likes)}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-muted">Comments / Shares</dt>
                  <dd className="font-medium text-ink tabular-nums">
                    {fmtCount(summary.latest_comments)} / {fmtCount(summary.latest_shares)}
                  </dd>
                </div>
              </dl>
            </div>
          </div>
        </>
      ) : null}

      {rows && rows.length > 0 ? (
        <div tabIndex={0} role="region" aria-label="Submission authenticity checks" className="slash-table-wrapper">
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
                  Checks
                </th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                  Views / Likes / Comments / Shares
                </th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                  Gross / Eligible
                </th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">
                  Source & Flags
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.submission_id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                    <div>{r.campaign_title}</div>
                    <div className="text-xs font-normal uppercase text-muted">{r.platform}</div>
                  </th>
                  <td data-label="Status" className="border-b border-border px-4 py-3">
                    <StatusIndicator
                      label={r.authenticity_status.replaceAll("_", " ")}
                      tone={
                        r.authenticity_status === "eligible"
                          ? "success"
                          : r.authenticity_status === "on_hold"
                            ? "danger"
                            : "warning"
                      }
                    />
                  </td>
                  <td data-label="Checks" className="border-b border-border px-4 py-3 tabular-nums">
                    {passedCount(r.checks)} / 5
                  </td>
                  <td data-label="Metrics" className="border-b border-border px-4 py-3 text-xs tabular-nums">
                    {fmtCount(r.latest_views)} / {fmtCount(r.latest_likes)} / {fmtCount(r.latest_comments)} /{" "}
                    {fmtCount(r.latest_shares)}
                    {r.views_growth_pct !== null ? (
                      <div className="text-muted">Growth: {r.views_growth_pct.toFixed(1)}%</div>
                    ) : null}
                  </td>
                  <td data-label="Balance" className="border-b border-border px-4 py-3 text-xs tabular-nums">
                    <div>Est: {fmtMoney(r.gross_estimated_amount, r.currency)}</div>
                    <div className="font-semibold text-ink">
                      Eligible: {r.eligible_amount !== null ? fmtMoney(r.eligible_amount, r.currency) : "Withheld"}
                    </div>
                  </td>
                  <td data-label="Source & Flags" className="border-b border-border px-4 py-3 text-xs">
                    <div className="text-ink">{r.verification_source}</div>
                    {r.hold_reasons.length > 0 ? (
                      <ul className="mt-1 space-y-0.5 text-danger">
                        {r.hold_reasons.map((reason) => (
                          <li key={reason}>{formatHoldReason(reason)}</li>
                        ))}
                      </ul>
                    ) : !r.checks.ownership_verified ? (
                      <div className="mt-1 text-muted">ownership unverified</div>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
