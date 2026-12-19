"use client";

import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface ReportRow {
  id: string;
  target_type: string;
  target_id: string;
  reason: string;
  status: string;
  created_at: string;
}

export default function AdminReportsPage() {
  const [items, setItems] = useState<ReportRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<ReportRow[]>("/admin/reports");
    if (res.ok && res.data) setItems(res.data);
    else setError(res.errorMessage ?? "Unable to load reports.");
  }

  useEffect(() => {
    load();
  }, []);

  async function resolve(id: string, status: "resolved" | "dismissed") {
    const res = await apiRequest(`/admin/reports/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Action failed.");
    else await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Abuse reports" navItems={ADMIN_NAV} activePath="/admin/reports">
      <div className="space-y-4">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {!items && !error ? (
          <LoadingState />
        ) : items && items.length === 0 ? (
          <EmptyState title="No abuse reports" description="Open moderation reports submitted by users appear here." />
        ) : items ? (
          <div className="space-y-3">
            {items.map((r) => (
              <div key={r.id} className="rounded-card border border-border bg-surface p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase text-muted">{r.target_type} / {r.target_id}</span>
                  <StatusIndicator label={r.status} />
                </div>
                <p className="text-sm text-ink">{r.reason}</p>
                {r.status === "open" ? (
                  <div className="flex gap-2 pt-1">
                    <Button size="sm" onClick={() => resolve(r.id, "resolved")}>Resolve</Button>
                    <Button size="sm" variant="secondary" onClick={() => resolve(r.id, "dismissed")}>Dismiss</Button>
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </WorkspaceShell>
  );
}
