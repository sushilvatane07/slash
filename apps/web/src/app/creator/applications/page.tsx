"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface AppItem {
  id: string;
  campaign_title: string;
  campaign_slug: string;
  status: string;
  applied_at: string;
  decision_comment: string | null;
}

export default function CreatorApplicationsPage() {
  const [items, setItems] = useState<AppItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<{ items: AppItem[] }>("/creator/applications");
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to load applications.");
      return;
    }
    setItems(res.data.items);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleWithdraw(id: string) {
    setError(null);
    setActionMsg(null);
    const res = await apiRequest(`/creator/applications/${id}/withdraw`, { method: "POST" });
    if (!res.ok) {
      setError(res.errorMessage ?? "Failed to withdraw application.");
      return;
    }
    setActionMsg("Application withdrawn.");
    await load();
  }

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Applications"
      navItems={CREATOR_NAV}
      activePath="/creator/applications"
    >
      <div className="space-y-4">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {actionMsg ? (
          <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">
            {actionMsg}
          </p>
        ) : null}
        {!items && !error ? (
          <LoadingState label="Loading applications..." />
        ) : items && items.length === 0 ? (
          <EmptyState
            title="No applications submitted yet"
            description="Apply to published campaigns from verified agencies to track decisions here."
            action={
              <Link
                href="/campaigns"
                className="inline-flex min-h-[40px] items-center rounded-control border border-accent bg-accent px-4 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Browse campaigns
              </Link>
            }
          />
        ) : items ? (
          <div tabIndex={0} role="region" aria-label="My applications" className="slash-table-wrapper">
            <table className="slash-table text-sm">
              <thead>
                <tr>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Applied</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Comment</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                      <Link href={`/campaigns/${item.campaign_slug}`} className="text-accent hover:underline">
                        {item.campaign_title}
                      </Link>
                    </th>
                    <td data-label="Status" className="border-b border-border px-4 py-3">
                      <StatusIndicator
                        label={item.status}
                        tone={item.status === "accepted" ? "success" : item.status === "rejected" ? "danger" : "neutral"}
                      />
                    </td>
                    <td data-label="Applied" className="border-b border-border px-4 py-3 tabular-nums">
                      {item.applied_at.slice(0, 10)}
                    </td>
                    <td data-label="Comment" className="border-b border-border px-4 py-3 text-muted">
                      {item.decision_comment ?? "None"}
                    </td>
                    <td data-label="Action" className="border-b border-border px-4 py-3">
                      {item.status === "pending" ? (
                        <Button size="sm" variant="secondary" onClick={() => handleWithdraw(item.id)}>
                          Withdraw
                        </Button>
                      ) : (
                        <span className="text-xs text-muted">Closed</span>
                      )}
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
