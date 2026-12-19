"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface CampaignRow {
  id: string;
  title: string;
  slug: string;
  platform: string;
  category: string;
  status: string;
  application_deadline: string;
}

export default function AgencyCampaignsPage() {
  const [items, setItems] = useState<CampaignRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<{ items: CampaignRow[] }>("/agency/campaigns");
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to load campaigns.");
      return;
    }
    setItems(res.data.items);
  }

  useEffect(() => {
    load();
  }, []);

  async function transition(id: string, status: string) {
    setError(null);
    setNotice(null);
    const res = await apiRequest(`/agency/campaigns/${id}/transition`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Transition failed.");
      return;
    }
    setNotice(`Campaign status updated to ${status}.`);
    await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Campaigns" navItems={AGENCY_NAV} activePath="/agency/campaigns">
      <div className="space-y-4">
        <div className="flex justify-end">
          <Link
            href="/agency/campaigns/new"
            className="inline-flex min-h-[40px] items-center rounded-control border border-accent bg-accent px-4 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
          >
            Create draft campaign
          </Link>
        </div>

        {error ? <ErrorState title="Action blocked" description={error} /> : null}
        {notice ? <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">{notice}</p> : null}

        {!items && !error ? (
          <LoadingState label="Loading campaigns..." />
        ) : items && items.length === 0 ? (
          <EmptyState title="No campaigns created yet" description="Create a draft campaign. Publishing requires completed organization verification." />
        ) : items ? (
          <div tabIndex={0} role="region" aria-label="Agency campaigns" className="slash-table-wrapper">
            <table className="slash-table text-sm">
              <thead>
                <tr>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Title</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Platform</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Deadline</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.id}>
                    <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                      <Link href={`/agency/campaigns/${c.id}`} className="text-accent hover:underline">
                        {c.title}
                      </Link>
                    </th>
                    <td data-label="Platform" className="border-b border-border px-4 py-3 uppercase text-xs">{c.platform}</td>
                    <td data-label="Status" className="border-b border-border px-4 py-3">
                      <StatusIndicator label={c.status} tone={c.status === "published" || c.status === "active" ? "success" : "neutral"} />
                    </td>
                    <td data-label="Deadline" className="border-b border-border px-4 py-3 tabular-nums">{c.application_deadline.slice(0, 10)}</td>
                    <td data-label="Actions" className="border-b border-border px-4 py-3">
                      <div className="flex flex-wrap gap-2">
                        <Link href={`/agency/campaigns/${c.id}/edit`} className="text-xs font-medium text-accent hover:underline self-center">
                          Edit
                        </Link>
                        {c.status === "draft" ? (
                          <Button size="sm" onClick={() => transition(c.id, "published")}>Publish</Button>
                        ) : null}
                        {c.status === "published" || c.status === "active" ? (
                          <Button size="sm" variant="secondary" onClick={() => transition(c.id, "paused")}>Pause</Button>
                        ) : null}
                        {c.status === "paused" ? (
                          <Button size="sm" onClick={() => transition(c.id, "active")}>Resume</Button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
