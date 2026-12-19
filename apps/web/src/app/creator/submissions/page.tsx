import Link from "next/link";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { EmptyState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface SubmissionItem {
  id: string;
  campaign_title: string;
  platform: string;
  current_version_number: number;
  status: string;
  submitted_at: string;
}

export default async function CreatorSubmissionsPage() {
  await requireServerUser(["creator"]);
  const items = await serverApiGet<SubmissionItem[]>("/creator/submissions");

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Submissions"
      navItems={CREATOR_NAV}
      activePath="/creator/submissions"
    >
      {!items || items.length === 0 ? (
        <EmptyState
          title="No video submissions yet"
          description="Submit published YouTube, Instagram Reels, or TikTok URLs from Active campaigns."
        />
      ) : (
        <div tabIndex={0} role="region" aria-label="My submissions" className="slash-table-wrapper">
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
              {items.map((item) => (
                <tr key={item.id}>
                  <th scope="row" className="border-b border-border px-4 py-3 font-medium">{item.campaign_title}</th>
                  <td data-label="Platform" className="border-b border-border px-4 py-3 uppercase text-xs">{item.platform}</td>
                  <td data-label="Version" className="border-b border-border px-4 py-3 tabular-nums">v{item.current_version_number}</td>
                  <td data-label="Status" className="border-b border-border px-4 py-3">
                    <StatusIndicator
                      label={item.status}
                      tone={item.status === "approved" ? "success" : item.status === "changes_requested" ? "warning" : "info"}
                    />
                  </td>
                  <td data-label="Action" className="border-b border-border px-4 py-3">
                    <Link href={`/creator/submissions/${item.id}`} className="font-medium text-accent hover:underline">
                      View history
                    </Link>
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
