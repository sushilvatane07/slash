import { cookies } from "next/headers";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { ErrorState, MetricCard } from "@/components/ui/DataStates";
import { API_BASE_URL } from "@/lib/api-client";
import { requireServerUser } from "@/lib/server-auth";

interface DashboardMetricItem {
  key: string;
  label: string;
  value: number | null;
  calculation: string;
  data_source: string;
  freshness: string;
  unavailable_reason: string | null;
}

export default async function AdminDashboardPage() {
  await requireServerUser(["admin"]);
  const cookieStore = await cookies();
  const cookieName = process.env.SESSION_COOKIE_NAME ?? "slash_session";
  const token = cookieStore.get(cookieName)?.value;

  let metrics: DashboardMetricItem[] | null = null;
  if (token) {
    try {
      const res = await fetch(`${API_BASE_URL}/admin/dashboard`, {
        headers: { Cookie: `${cookieName}=${token}` },
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      });
      if (res.ok) {
        const body = (await res.json()) as { metrics: DashboardMetricItem[] };
        metrics = body.metrics;
      }
    } catch {
      metrics = null;
    }
  }

  return (
    <WorkspaceShell
      workspaceLabel="Administration"
      title="Dashboard"
      navItems={ADMIN_NAV}
      activePath="/admin/dashboard"
    >
      {!metrics ? (
        <ErrorState
          title="Admin metrics unavailable"
          description="Unable to load platform health metrics from the backend API."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {metrics.map((m) => (
            <MetricCard
              key={m.key}
              label={m.label}
              value={m.value}
              source={m.data_source}
              freshness={m.freshness.slice(0, 19).replace("T", " ") + " UTC"}
              unavailableReason={m.unavailable_reason ?? "Data unavailable"}
            />
          ))}
        </div>
      )}
    </WorkspaceShell>
  );
}
