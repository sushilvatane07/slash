"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface SubmissionDetail {
  id: string;
  campaign_title: string;
  platform: string;
  current_version_number: number;
  status: string;
  ownership_status: string;
  owner_channel_id: string | null;
  last_stats_sync_status: string | null;
  versions: Array<{
    id: string;
    version_number: number;
    normalized_url: string;
    notes: string | null;
    created_at: string;
  }>;
  reviews: Array<{
    id: string;
    previous_status: string;
    new_status: string;
    comment: string | null;
    reviewed_at: string;
  }>;
}

interface MetricSummary {
  latest_metrics: Array<{
    metric_name: string;
    metric_value: number | null;
    verification_status: string;
    captured_at: string;
  }>;
}

export default function CreatorSubmissionDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<SubmissionDetail | null>(null);
  const [metrics, setMetrics] = useState<MetricSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [videoUrl, setVideoUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const [subRes, metRes] = await Promise.all([
      apiRequest<SubmissionDetail>(`/creator/submissions/${params.id}`),
      apiRequest<MetricSummary>(`/metrics/submissions/${params.id}`),
    ]);
    if (!subRes.ok || !subRes.data) {
      setError(subRes.errorMessage ?? "Unable to load submission.");
      return;
    }
    setData(subRes.data);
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
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Sync failed.");
      return;
    }
    setMsg(res.data.message ?? `Ownership: ${res.data.ownership_status}, Stats: ${res.data.stats_sync_status}`);
    await load();
  }

  async function handleResubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMsg(null);
    const res = await apiRequest(`/creator/submissions/${params.id}/resubmit`, {
      method: "POST",
      body: JSON.stringify({ video_url: videoUrl, notes: notes || null }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Resubmission failed.");
      return;
    }
    setMsg("Updated video URL submitted.");
    setVideoUrl("");
    setNotes("");
    await load();
  }

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title={data ? data.campaign_title : "Submission detail"}
      navItems={CREATOR_NAV}
      activePath="/creator/submissions"
    >
      <div className="space-y-6">
        <Link href="/creator/submissions" className="text-sm font-medium text-accent hover:underline">
          Back to submissions
        </Link>
        {error ? <ErrorState title="Error" description={error} /> : null}
        {msg ? <p role="status" className="rounded-control border border-accent/30 bg-accent-subtle px-3 py-2 text-sm text-ink">{msg}</p> : null}

        {!data && !error ? (
          <LoadingState label="Loading submission..." />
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

            <section className="rounded-card border border-border bg-surface p-4 space-y-3">
              <h2 className="text-sm font-semibold text-ink">Version history</h2>
              <ul className="space-y-2 text-sm">
                {data.versions.map((v) => (
                  <li key={v.id} className="rounded-control border border-border bg-canvas p-3">
                    <p className="font-medium text-ink">Version {v.version_number}</p>
                    <p className="break-all text-xs text-accent">{v.normalized_url}</p>
                    {v.notes ? <p className="mt-1 text-xs text-muted">{v.notes}</p> : null}
                  </li>
                ))}
              </ul>
            </section>

            <section className="rounded-card border border-border bg-surface p-4 space-y-3">
              <h2 className="text-sm font-semibold text-ink">Review history</h2>
              {data.reviews.length === 0 ? (
                <p className="text-sm text-muted">No reviews recorded yet.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {data.reviews.map((r) => (
                    <li key={r.id} className="rounded-control border border-border bg-canvas p-3">
                      <p className="font-medium text-ink">
                        {r.previous_status} to {r.new_status}
                      </p>
                      <p className="text-xs text-muted">{r.reviewed_at.slice(0, 19).replace("T", " ")} UTC</p>
                      {r.comment ? <p className="mt-1 text-sm text-ink">{r.comment}</p> : null}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            {data.status === "changes_requested" ? (
              <form onSubmit={handleResubmit} className="rounded-card border border-border bg-surface p-4 space-y-4">
                <h2 className="text-sm font-semibold text-ink">Resubmit revised version</h2>
                <FormField id="resub-url" label="Updated video URL" required>
                  <Input id="resub-url" type="url" required value={videoUrl} onChange={(e) => setVideoUrl(e.target.value)} />
                </FormField>
                <FormField id="resub-notes" label="Revision notes">
                  <Textarea id="resub-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
                </FormField>
                <Button type="submit">Submit new version</Button>
              </form>
            ) : null}
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
