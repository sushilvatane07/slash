import Link from "next/link";
import { redirect } from "next/navigation";
import { requireServerUser } from "@/lib/server-auth";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";

export default async function CreatorCampaignByIdPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  await requireServerUser(["creator"]);
  const { id } = await params;
  if (!id) redirect("/creator/campaigns");

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Campaign detail"
      navItems={CREATOR_NAV}
      activePath="/creator/campaigns"
    >
      <div className="rounded-card border border-border bg-surface p-6 text-sm text-muted">
        <p>Campaign reference: {id}</p>
        <p className="mt-2">
          Public campaign discovery and application forms are served by slug on{" "}
          <Link href="/campaigns" className="text-accent underline">
            /campaigns
          </Link>
          .
        </p>
      </div>
    </WorkspaceShell>
  );
}
