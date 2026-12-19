import Link from "next/link";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface SubRow {
  id: string;
  campaign_title: string;
  platform: string;
  current_version_number: number;
  status: string;
}

export default async function AgencySubmissionsPage() {
  await requireServerUser(["agency"]);
  const items = await serverApiGet<SubRow[]>("/agency/submissions");

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Submissions" navItems={AGENCY_NAV} activePath="/agency/submissions">
      {!items || items.length === 0 ? (
        <EmptyState title="No video submissions to review" description="Accepted creators submit published video URLs here." />
      ) : (
        <div tabIndex={0} role="region" aria-label="Agency submissions" className="slash-table-wrapper">
          <table className="slash-table text-sm">
            <thead>
              <tr>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Platform</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Version</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Action</th>
              </tr>
            </thead>
            <tbody>
              {items.map((s) => (
                <tr key={s.id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-medium">{s.campaign_title}</th>
                  <td data-label="Platform" className="border-b border-border px-4 py-3 uppercase text-xs">{s.platform}</td>
                  <td data-label="Version" className="border-b border-border px-4 py-3 tabular-nums">v{s.current_version_number}</td>
                  <td data-label="Status" className="border-b border-border px-4 py-3">
                    <StatusIndicator label={s.status} tone={s.status === "approved" ? "success" : "info"} />
                  </td>
                  <td data-label="Action" className="border-b border-border px-4 py-3">
                    <Link href={`/agency/submissions/${s.id}`} className="font-medium text-accent hover:underline">Review</Link>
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
