import Link from "next/link";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface AppRow {
  id: string;
  campaign_title: string;
  creator_display_name: string | null;
  status: string;
  applied_at: string;
}

export default async function AgencyApplicationsPage() {
  await requireServerUser(["agency"]);
  const body = await serverApiGet<{ items: AppRow[] }>("/agency/applications");
  const items = body?.items ?? [];

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Applications" navItems={AGENCY_NAV} activePath="/agency/applications">
      {items.length === 0 ? (
        <EmptyState title="No applications to review" description="Creator applications for your organization's campaigns appear here." />
      ) : (
        <div tabIndex={0} role="region" aria-label="Campaign applications" className="slash-table-wrapper">
          <table className="slash-table text-sm">
            <thead>
              <tr>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Creator</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Applied</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-medium">{a.campaign_title}</th>
                  <td data-label="Creator" className="border-b border-border px-4 py-3">{a.creator_display_name ?? "Creator"}</td>
                  <td data-label="Status" className="border-b border-border px-4 py-3">
                    <StatusIndicator label={a.status} tone={a.status === "accepted" ? "success" : a.status === "rejected" ? "danger" : "neutral"} />
                  </td>
                  <td data-label="Applied" className="border-b border-border px-4 py-3 tabular-nums">{a.applied_at.slice(0, 10)}</td>
                  <td data-label="Action" className="border-b border-border px-4 py-3">
                    <Link href={`/agency/applications/${a.id}`} className="font-medium text-accent hover:underline">Review</Link>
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
