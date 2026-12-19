import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface AnalyticsRow {
  campaign_id: string;
  title: string;
  platform: string;
  status: string;
  applications: number;
  accepted_creators: number;
  submissions: number;
  approved_submissions: number;
  current_approved_views: number | null;
  views_status: string;
}

export default async function AgencyAnalyticsPage() {
  await requireServerUser(["agency"]);
  const body = await serverApiGet<{ data_note: string; campaigns: AnalyticsRow[] }>("/agency/analytics");
  const rows = body?.campaigns ?? [];

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Analytics" navItems={AGENCY_NAV} activePath="/agency/analytics">
      <div className="space-y-4">
        {body?.data_note ? <p className="text-xs text-muted">{body.data_note}</p> : null}
        {rows.length === 0 ? (
          <EmptyState title="No campaign analytics yet" description="Create campaigns to view real-time operational counts and verified metric snapshots." />
        ) : (
          <div tabIndex={0} role="region" aria-label="Campaign analytics" className="slash-table-wrapper">
            <table className="slash-table text-sm">
              <thead>
                <tr>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Applications</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Accepted</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Approved videos</th>
                  <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Current views</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.campaign_id}>
                    <th scope="row" className="border-b border-border px-4 py-3 font-medium">{r.title}</th>
                    <td data-label="Applications" className="border-b border-border px-4 py-3 tabular-nums">{r.applications}</td>
                    <td data-label="Accepted" className="border-b border-border px-4 py-3 tabular-nums">{r.accepted_creators}</td>
                    <td data-label="Approved videos" className="border-b border-border px-4 py-3 tabular-nums">{r.approved_submissions}</td>
                    <td data-label="Current views" className="border-b border-border px-4 py-3 tabular-nums text-muted">
                      {r.current_approved_views !== null ? r.current_approved_views : "Unavailable"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </WorkspaceShell>
  );
}
