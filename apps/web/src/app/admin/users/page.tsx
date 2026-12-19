"use client";

import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface UserRow {
  id: string;
  email: string;
  role: string;
  status: string;
  email_verified: boolean;
  created_at: string;
}

export default function AdminUsersPage() {
  const [items, setItems] = useState<UserRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<{ items: UserRow[] }>("/admin/users");
    if (res.ok && res.data) setItems(res.data.items);
    else setError(res.errorMessage ?? "Unable to load users.");
  }

  useEffect(() => {
    load();
  }, []);

  async function toggleStatus(user: UserRow) {
    setError(null);
    const next = user.status === "active" ? "disabled" : "active";
    const res = await apiRequest(`/admin/users/${user.id}/status`, {
      method: "POST",
      body: JSON.stringify({ status: next }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Status change failed.");
    else await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Users" navItems={ADMIN_NAV} activePath="/admin/users">
      <div className="space-y-4">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {!items && !error ? (
          <LoadingState />
        ) : items ? (
          <div tabIndex={0} role="region" aria-label="Users directory" className="slash-table-wrapper">
            <table className="slash-table text-sm">
              <thead>
                <tr>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Email</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Role</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((u) => (
                  <tr key={u.id}>
                    <th scope="row" className="border-b border-border px-4 py-3 font-medium">{u.email}</th>
                    <td data-label="Role" className="border-b border-border px-4 py-3 uppercase text-xs">{u.role}</td>
                    <td data-label="Status" className="border-b border-border px-4 py-3">
                      <StatusIndicator label={u.status} tone={u.status === "active" ? "success" : "danger"} />
                    </td>
                    <td data-label="Action" className="border-b border-border px-4 py-3">
                      <Button size="sm" variant="secondary" onClick={() => toggleStatus(u)}>
                        {u.status === "active" ? "Disable" : "Activate"}
                      </Button>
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
