"use client";

import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface CampRow {
  id: string;
  title: string;
  organization_name: string;
  platform: string;
  status: string;
}

export default function AdminCampaignsPage() {
  const [items, setItems] = useState<CampRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<CampRow[]>("/admin/campaigns");
    if (res.ok && res.data) setItems(res.data);
    else setError(res.errorMessage ?? "Unable to load campaigns.");
  }

  useEffect(() => {
    load();
  }, []);

  async function moderate(id: string, status: "paused" | "archived") {
    const res = await apiRequest(`/admin/campaigns/${id}/moderate`, {
      method: "POST",
      body: JSON.stringify({ status, reason: `Moderated to ${status} by administrator.` }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Moderation failed.");
    else await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Campaign moderation" navItems={ADMIN_NAV} activePath="/admin/campaigns">
      <div className="space-y-4">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {!items && !error ? (
          <LoadingState />
        ) : items && items.length === 0 ? (
          <EmptyState title="No campaigns" description="No campaigns exist in the database yet." />
        ) : items ? (
          <div tabIndex={0} role="region" aria-label="Campaign moderation queue" className="slash-table-wrapper">
            <table className="slash-table text-sm">
              <thead>
                <tr>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Agency</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.id}>
                    <th scope="row" className="border-b border-border px-4 py-3 font-medium">{c.title}</th>
                    <td data-label="Agency" className="border-b border-border px-4 py-3">{c.organization_name}</td>
                    <td data-label="Status" className="border-b border-border px-4 py-3"><StatusIndicator label={c.status} /></td>
                    <td data-label="Actions" className="border-b border-border px-4 py-3">
                      <div className="flex gap-2">
                        <Button size="sm" variant="secondary" onClick={() => moderate(c.id, "paused")}>Pause</Button>
                        <Button size="sm" variant="danger" onClick={() => moderate(c.id, "archived")}>Archive</Button>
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
