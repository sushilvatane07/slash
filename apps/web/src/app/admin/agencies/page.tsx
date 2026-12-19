import Link from "next/link";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface OrgRow {
  id: string;
  legal_name: string;
  business_email: string;
  contact_person: string;
  verification_status: string;
  created_at: string;
}

export default async function AdminAgenciesPage() {
  await requireServerUser(["admin"]);
  const body = await serverApiGet<{ items: OrgRow[] }>("/admin/agencies");
  const items = body?.items ?? [];

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Agencies" navItems={ADMIN_NAV} activePath="/admin/agencies">
      {items.length === 0 ? (
        <EmptyState title="No agencies registered" description="Agencies submitting onboarding details appear here for verification review." />
      ) : (
        <div tabIndex={0} role="region" aria-label="Agency verification queue" className="slash-table-wrapper">
          <table className="slash-table text-sm">
            <thead>
              <tr>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Legal name</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Contact</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Submitted</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((o) => (
                <tr key={o.id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-medium">{o.legal_name}</th>
                  <td data-label="Contact" className="border-b border-border px-4 py-3">{o.business_email}</td>
                  <td data-label="Status" className="border-b border-border px-4 py-3">
                    <StatusIndicator label={o.verification_status} tone={o.verification_status === "verified" ? "success" : o.verification_status === "pending" ? "warning" : "danger"} />
                  </td>
                  <td data-label="Submitted" className="border-b border-border px-4 py-3 tabular-nums">{o.created_at.slice(0, 10)}</td>
                  <td data-label="Action" className="border-b border-border px-4 py-3">
                    <Link href={`/admin/agencies/${o.id}`} className="font-medium text-accent hover:underline">Review</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </WorkspaceShell>
  );
}
