import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { ErrorState } from "@/components/ui/DataStates";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { serverApiGet } from "@/lib/server-api";
import { requireServerUser } from "@/lib/server-auth";

interface HealthPayload {
  environment: string;
  database: { status: string; error: string | null };
  outbox: { pending: number; delivered: number; failed: number };
  email_provider: string;
  fabric_export_enabled: boolean;
  launch_gates: Record<string, boolean>;
}

export default async function AdminSystemHealthPage() {
  await requireServerUser(["admin"]);
  const health = await serverApiGet<HealthPayload>("/admin/system-health");

  return (
    <WorkspaceShell workspaceLabel="Administration" title="System health" navItems={ADMIN_NAV} activePath="/admin/system-health">
      {!health ? (
        <ErrorState title="Health data unavailable" description="Unable to query /api/v1/admin/system-health." />
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-card border border-border bg-surface p-4 space-y-2">
              <p className="text-xs uppercase text-muted">Database</p>
              <StatusIndicator label={health.database.status} tone={health.database.status === "ok" ? "success" : "danger"} />
            </div>
            <div className="rounded-card border border-border bg-surface p-4 space-y-1">
              <p className="text-xs uppercase text-muted">Outbox queue</p>
              <p className="text-sm text-ink tabular-nums">
                Pending: {health.outbox.pending} / Delivered: {health.outbox.delivered} / Failed: {health.outbox.failed}
              </p>
            </div>
            <div className="rounded-card border border-border bg-surface p-4 space-y-2">
              <p className="text-xs uppercase text-muted">Email provider</p>
              <StatusIndicator label={health.email_provider} tone={health.email_provider === "unconfigured" ? "warning" : "success"} />
            </div>
          </div>

          <section className="rounded-card border border-border bg-surface p-6 space-y-3">
            <h2 className="text-sm font-semibold text-ink">Production launch gates</h2>
            <ul className="grid gap-2 sm:grid-cols-2">
              {Object.entries(health.launch_gates).map(([key, passed]) => (
                <li key={key} className="flex items-center justify-between gap-2 rounded-control border border-border bg-canvas px-3 py-2 text-xs">
                  <span className="font-mono text-ink">{key}</span>
                  <StatusIndicator label={passed ? "Ready" : "Blocked"} tone={passed ? "success" : "danger"} />
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </WorkspaceShell>
  );
}
