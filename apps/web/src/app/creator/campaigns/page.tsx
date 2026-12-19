import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { CampaignCard } from "@/components/ui/CampaignCard";
import { EmptyState, ErrorState } from "@/components/ui/DataStates";
import { fetchPublicCampaigns } from "@/lib/campaigns-server";
import { requireServerUser } from "@/lib/server-auth";

export default async function CreatorCampaignsPage() {
  await requireServerUser(["creator"]);
  const result = await fetchPublicCampaigns({});

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Discover campaigns"
      navItems={CREATOR_NAV}
      activePath="/creator/campaigns"
    >
      {!result.ok ? (
        <ErrorState
          title="Unable to load campaigns"
          description="Verify that the backend API service is reachable."
        />
      ) : !result.data || result.data.items.length === 0 ? (
        <EmptyState
          title="No published campaigns available"
          description="Campaigns published by verified agencies will appear here."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {result.data.items.map((c) => (
            <CampaignCard key={c.id} campaign={c} />
          ))}
        </div>
      )}
    </WorkspaceShell>
  );
}
