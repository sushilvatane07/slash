"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface CampaignDetail {
  id: string;
  title: string;
  slug: string;
  description: string;
  objective: string;
  platform: string;
  category: string;
  status: string;
  required_deliverables: string;
  max_creator_slots: number;
  application_deadline: string;
  submission_deadline: string;
}

export default function AgencyCampaignDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<CampaignDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<CampaignDetail>(`/agency/campaigns/${params.id}`);
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to load campaign.");
      return;
    }
    setData(res.data);
  }

  useEffect(() => {
    if (params.id) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function transition(status: string) {
    setError(null);
    const res = await apiRequest(`/agency/campaigns/${params.id}/transition`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Status transition failed.");
      return;
    }
    await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title={data ? data.title : "Campaign"} navItems={AGENCY_NAV} activePath="/agency/campaigns">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link href="/agency/campaigns" className="text-sm font-medium text-accent hover:underline">Back to campaigns</Link>
          <Link href={`/agency/campaigns/${params.id}/edit`} className="text-sm font-medium text-accent hover:underline">Edit campaign</Link>
        </div>
        {error ? <ErrorState title="Error" description={error} /> : null}
        {!data && !error ? (
          <LoadingState />
        ) : data ? (
          <div className="space-y-4 rounded-card border border-border bg-surface p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <StatusIndicator label={data.status} tone={data.status === "published" || data.status === "active" ? "success" : "neutral"} />
              <div className="flex flex-wrap gap-2">
                {data.status === "draft" ? <Button size="sm" onClick={() => transition("published")}>Publish</Button> : null}
                {(data.status === "published" || data.status === "active") ? (
                  <>
                    <Button size="sm" variant="secondary" onClick={() => transition("paused")}>Pause</Button>
                    <Button size="sm" variant="secondary" onClick={() => transition("completed")}>Complete</Button>
                  </>
                ) : null}
                {data.status === "completed" ? <Button size="sm" variant="secondary" onClick={() => transition("archived")}>Archive</Button> : null}
              </div>
            </div>
            <p className="text-sm text-muted">{data.description}</p>
            <dl className="grid gap-3 border-t border-border pt-4 text-xs text-muted sm:grid-cols-2">
              <div><dt>Platform</dt><dd className="text-ink uppercase">{data.platform}</dd></div>
              <div><dt>Category</dt><dd className="text-ink">{data.category}</dd></div>
              <div><dt>Slots</dt><dd className="text-ink tabular-nums">{data.max_creator_slots}</dd></div>
              <div><dt>Submission deadline</dt><dd className="text-ink tabular-nums">{data.submission_deadline.slice(0, 10)}</dd></div>
            </dl>
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
