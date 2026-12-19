import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface IntegrationItem {
  platform: string;
  configured: boolean;
  status: string;
  scraping_allowed: boolean;
}

export default async function AdminIntegrationsPage() {
  await requireServerUser(["admin"]);
  const body = await serverApiGet<{ providers: IntegrationItem[] }>("/integrations/status");
  const providers = body?.providers ?? [];

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Integrations" navItems={ADMIN_NAV} activePath="/admin/integrations">
      <div className="space-y-4">
        <p className="text-sm text-muted">Web scraping is prohibited. Social adapters remain disabled until approved API credentials and OAuth scopes are configured.</p>
        <div className="grid gap-4 sm:grid-cols-3">
          {providers.map((p) => (
            <div key={p.platform} className="rounded-card border border-border bg-surface p-4 space-y-2">
              <p className="text-sm font-semibold uppercase text-ink">{p.platform}</p>
              <StatusIndicator label={p.status} tone={p.configured ? "success" : "warning"} />
              <p className="text-xs text-muted">Scraping allowed: {p.scraping_allowed ? "Yes" : "No"}</p>
            </div>
          ))}
        </div>
      </div>
    </WorkspaceShell>
  );
}
