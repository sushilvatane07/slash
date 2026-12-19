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

interface AppDetail {
  id: string;
  campaign_title: string;
  creator_display_name: string | null;
  message: string;
  status: string;
  decision_comment: string | null;
}

export default function AgencyApplicationDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<AppDetail | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<AppDetail>(`/agency/applications/${params.id}`);
    if (res.ok && res.data) setData(res.data);
    else setError(res.errorMessage ?? "Unable to load application.");
  }

  useEffect(() => {
    if (params.id) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function decide(decision: "accepted" | "rejected") {
    setError(null);
    setMsg(null);
    const res = await apiRequest(`/agency/applications/${params.id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, decision_comment: comment || null }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Decision failed.");
      return;
    }
    setMsg(`Application ${decision}.`);
    await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Review application" navItems={AGENCY_NAV} activePath="/agency/applications">
      <div className="space-y-4">
        <Link href="/agency/applications" className="text-sm font-medium text-accent hover:underline">Back to applications</Link>
        {error ? <ErrorState title="Error" description={error} /> : null}
        {msg ? <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">{msg}</p> : null}
        {!data && !error ? (
          <LoadingState />
        ) : data ? (
          <div className="max-w-2xl space-y-4 rounded-card border border-border bg-surface p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-ink">{data.campaign_title}</h2>
              <StatusIndicator label={data.status} tone={data.status === "accepted" ? "success" : "neutral"} />
            </div>
            <p className="text-xs text-muted">Applicant: {data.creator_display_name ?? "Creator"}</p>
            <p className="whitespace-pre-line rounded-control border border-border bg-canvas p-3 text-sm text-ink">{data.message}</p>
            {data.status === "pending" ? (
              <div className="space-y-3 border-t border-border pt-4">
                <FormField id="dec-comment" label="Decision comment" helperText="Required when rejecting.">
                  <Textarea id="dec-comment" value={comment} onChange={(e) => setComment(e.target.value)} />
                </FormField>
                <div className="flex gap-2">
                  <Button onClick={() => decide("accepted")}>Accept creator</Button>
                  <Button variant="danger" onClick={() => decide("rejected")}>Reject</Button>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
