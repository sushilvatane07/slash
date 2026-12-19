"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { ADMIN_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Textarea } from "@/components/ui/FormControls";
import { ConfirmDialog } from "@/components/ui/Modal";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface OrgDetail {
  id: string;
  legal_name: string;
  business_email: string;
  contact_person: string;
  website: string | null;
  description: string | null;
  verification_status: string;
  verification_comment: string | null;
}

export default function AdminAgencyDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [data, setData] = useState<OrgDetail | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [confirmRemove, setConfirmRemove] = useState(false);

  async function load() {
    const res = await apiRequest<OrgDetail>(`/admin/agencies/${params.id}`);
    if (res.ok && res.data) setData(res.data);
    else setError(res.errorMessage ?? "Unable to load organization.");
  }

  useEffect(() => {
    if (params.id) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function decide(status: "verified" | "rejected" | "suspended") {
    setError(null);
    setMsg(null);
    const res = await apiRequest(`/admin/agencies/${params.id}/decision`, {
      method: "POST",
      body: JSON.stringify({ status, comment: comment || null }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Decision failed.");
    else {
      setMsg(`Agency marked ${status}.`);
      setComment("");
      await load();
    }
  }

  async function handleBan() {
    setError(null);
    setMsg(null);
    const res = await apiRequest<{ campaigns_paused: number; members_disabled: number }>(
      `/admin/agencies/${params.id}/ban`,
      {
        method: "POST",
        body: JSON.stringify({
          reason: comment.trim() || "Banned by platform administrator.",
          disable_member_accounts: true,
        }),
      },
    );
    if (!res.ok || !res.data) setError(res.errorMessage ?? "Ban failed.");
    else {
      setMsg(
        `Agency banned. Campaigns paused: ${res.data.campaigns_paused}, accounts disabled: ${res.data.members_disabled}.`,
      );
      setComment("");
      await load();
    }
  }

  async function handleRemoveConfirmed() {
    setConfirmRemove(false);
    setError(null);
    const qs = comment.trim() ? `?reason=${encodeURIComponent(comment.trim())}` : "";
    const res = await apiRequest(`/admin/agencies/${params.id}${qs}`, {
      method: "DELETE",
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Failed to remove agency.");
      return;
    }
    router.push("/admin/agencies");
    router.refresh();
  }

  return (
    <WorkspaceShell workspaceLabel="Administration" title="Agency review" navItems={ADMIN_NAV} activePath="/admin/agencies">
      <div className="space-y-4">
        <Link href="/admin/agencies" className="text-sm font-medium text-accent hover:underline">Back to agencies</Link>
        {error ? <ErrorState title="Error" description={error} /> : null}
        {msg ? <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">{msg}</p> : null}
        {!data && !error ? (
          <LoadingState />
        ) : data ? (
          <div className="max-w-2xl space-y-4 rounded-card border border-border bg-surface p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-ink">{data.legal_name}</h2>
              <StatusIndicator label={data.verification_status} tone={data.verification_status === "verified" ? "success" : "warning"} />
            </div>
            <dl className="grid gap-2 text-sm text-muted">
              <div><dt className="inline font-medium text-ink">Contact: </dt><dd className="inline">{data.contact_person} ({data.business_email})</dd></div>
              <div><dt className="inline font-medium text-ink">Website: </dt><dd className="inline">{data.website ?? "None provided"}</dd></div>
              <div><dt className="inline font-medium text-ink">Description: </dt><dd className="inline">{data.description ?? "None provided"}</dd></div>
            </dl>
            <div className="space-y-3 border-t border-border pt-4">
              <FormField id="adm-comment" label="Decision / ban / removal reason" helperText="Required for reject, suspend, or ban (min 5 characters for ban).">
                <Textarea id="adm-comment" value={comment} onChange={(e) => setComment(e.target.value)} />
              </FormField>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => decide("verified")}>Verify agency</Button>
                <Button size="sm" variant="secondary" onClick={() => decide("suspended")}>Suspend</Button>
                <Button size="sm" variant="secondary" onClick={() => decide("rejected")}>Reject</Button>
                <Button size="sm" variant="danger" onClick={handleBan}>Ban agency</Button>
                <Button size="sm" variant="danger" onClick={() => setConfirmRemove(true)}>Remove permanently</Button>
              </div>
            </div>
          </div>
        ) : null}

        <ConfirmDialog
          open={confirmRemove}
          onCancel={() => setConfirmRemove(false)}
          onConfirm={handleRemoveConfirmed}
          title="Remove agency permanently?"
          description="This permanently deletes this agency along with all of its campaigns, applications, participants, submissions, and metric snapshots. This cannot be undone."
          confirmLabel="Remove agency"
          destructive
        />
      </div>
    </WorkspaceShell>
  );
}
