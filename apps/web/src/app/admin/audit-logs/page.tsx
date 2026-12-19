import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface AuditRow {
  id: string;
  action: string;
  actor_role: string | null;
  resource_type: string;
  resource_id: string;
  created_at: string;
}

export default async function AdminAuditLogsPage() {
  await requireServerUser(["admin"]);
  const rows = await serverApiGet<AuditRow[]>("/admin/audit-logs?limit=100");

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Audit logs" navItems={ADMIN_NAV} activePath="/admin/audit-logs">
      {!rows || rows.length === 0 ? (
        <EmptyState title="No audit events" description="Security and domain events are recorded append-only in PostgreSQL." />
      ) : (
        <div tabIndex={0} role="region" aria-label="Audit logs" className="slash-table-wrapper">
          <table className="slash-table text-sm">
            <thead>
              <tr>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Timestamp (UTC)</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Role</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Resource</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-normal tabular-nums text-xs">
                    {r.created_at.slice(0, 19).replace("T", " ")}
                  </th>
                  <td data-label="Action" className="border-b border-border px-4 py-3 font-medium">{r.action}</td>
                  <td data-label="Role" className="border-b border-border px-4 py-3 uppercase text-xs">{r.actor_role ?? "system"}</td>
                  <td data-label="Resource" className="border-b border-border px-4 py-3 text-xs text-muted">{r.resource_type}:{r.resource_id.slice(0, 8)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </WorkspaceShell>
  );
}
