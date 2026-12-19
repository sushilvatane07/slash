"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Textarea } from "@/components/ui/FormControls";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface SubDetail {
  id: string;
  campaign_title: string;
  platform: string;
  current_version_number: number;
  status: string;
  ownership_status: string;
  owner_channel_id: string | null;
  versions: Array<{ id: string; version_number: number; normalized_url: string; notes: string | null }>;
  reviews: Array<{ id: string; previous_status: string; new_status: string; comment: string | null; reviewed_at: string }>;
}

interface MetricSummary {
  latest_metrics: Array<{ metric_name: string; metric_value: number | null; verification_status: string }>;
}

export default function AgencySubmissionReviewPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<SubDetail | null>(null);
  const [metrics, setMetrics] = useState<MetricSummary | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const [subRes, metRes] = await Promise.all([
      apiRequest<SubDetail>(`/agency/submissions/${params.id}`),
      apiRequest<MetricSummary>(`/metrics/submissions/${params.id}`),
    ]);
    if (subRes.ok && subRes.data) setData(subRes.data);
    else setError(subRes.errorMessage ?? "Unable to load submission.");
    if (metRes.ok && metRes.data) setMetrics(metRes.data);
  }

  useEffect(() => {
    if (params.id) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function handleSyncStats() {
    setError(null);
    setMsg(null);
    const res = await apiRequest<{ message?: string; ownership_status: string; stats_sync_status: string }>(
      `/submissions/${params.id}/sync-stats`,
      { method: "POST" },
    );
    if (!res.ok || !res.data) setError(res.errorMessage ?? "Sync failed.");
    else setMsg(res.data.message ?? `Ownership: ${res.data.ownership_status}, Stats: ${res.data.stats_sync_status}`);
    await load();
  }

  async function submitReview(decision: "under_review" | "changes_requested" | "approved" | "rejected") {
    setError(null);
    setMsg(null);
    const res = await apiRequest(`/agency/submissions/${params.id}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, comment: comment || null }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Review failed.");
      return;
    }
    setMsg(`Submission marked ${decision}.`);
    setComment("");
    await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Review submission" navItems={AGENCY_NAV} activePath="/agency/submissions">
      <div className="space-y-4">
        <Link href="/agency/submissions" className="text-sm font-medium text-accent hover:underline">Back to submissions</Link>
        {error ? <ErrorState title="Error" description={error} /> : null}
        {msg ? <p role="status" className="rounded-control border border-accent/30 bg-accent-subtle px-3 py-2 text-sm text-ink">{msg}</p> : null}
        {!data && !error ? (
          <LoadingState />
        ) : data ? (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <StatusIndicator label={data.status} tone={data.status === "approved" ? "success" : "info"} />
                <StatusIndicator
                  label={`Owner: ${data.ownership_status}`}
                  tone={data.ownership_status === "verified_owner" ? "success" : data.ownership_status === "owner_mismatch" ? "danger" : "neutral"}
                />
                <span className="text-xs uppercase text-muted">{data.platform} / v{data.current_version_number}</span>
              </div>
              <Button size="sm" variant="secondary" onClick={handleSyncStats}>
                Check owner and sync stats
              </Button>
            </div>

            <section className="rounded-card border border-border bg-surface p-4 space-y-3">
              <h2 className="text-sm font-semibold text-ink">Link statistics (views, likes, comments)</h2>
              {!metrics || metrics.latest_metrics.length === 0 ? (
                <p className="text-sm text-muted">No verified statistics recorded yet.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-3">
                  {metrics.latest_metrics.map((m) => (
                    <div key={m.metric_name} className="rounded-control border border-border bg-canvas p-3">
                      <p className="text-xs uppercase text-muted">{m.metric_name}</p>
                      <p className="mt-1 text-lg font-semibold text-ink tabular-nums">
                        {m.metric_value !== null ? m.metric_value : "Unavailable"}
                      </p>
                      <p className="text-[11px] text-muted">{m.verification_status}</p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="rounded-card border border-border bg-surface p-4 space-y-2">
              <h2 className="text-sm font-semibold text-ink">Submitted versions</h2>
              {data.versions.map((v) => (
                <div key={v.id} className="rounded-control border border-border bg-canvas p-3">
                  <p className="text-xs font-semibold text-ink">Version {v.version_number}</p>
                  <p className="break-all text-sm text-accent">{v.normalized_url}</p>
                  {v.notes ? <p className="mt-1 text-xs text-muted">{v.notes}</p> : null}
                </div>
              ))}
            </section>

            <section className="rounded-card border border-border bg-surface p-4 space-y-3">
              <h2 className="text-sm font-semibold text-ink">Review decision</h2>
              <FormField id="rev-comment" label="Review comment" helperText="Required when requesting changes or rejecting.">
                <Textarea id="rev-comment" value={comment} onChange={(e) => setComment(e.target.value)} />
              </FormField>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => submitReview("approved")}>Approve</Button>
                <Button size="sm" variant="secondary" onClick={() => submitReview("changes_requested")}>Request revision</Button>
                <Button size="sm" variant="danger" onClick={() => submitReview("rejected")}>Reject</Button>
              </div>
            </section>
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
