"use client";

import { useEffect, useState } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Textarea } from "@/components/ui/FormControls";
import { Modal } from "@/components/ui/Modal";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface MemberRow {
  id: string;
  campaign_title: string;
  creator_user_id: string;
  creator_display_name: string | null;
  status: string;
  joined_at: string;
}

interface BanRow {
  id: string;
  creator_user_id: string;
  creator_display_name: string | null;
  reason: string;
  created_at: string;
}

export default function AgencyParticipantsPage() {
  const [members, setMembers] = useState<MemberRow[] | null>(null);
  const [bans, setBans] = useState<BanRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [banTarget, setBanTarget] = useState<MemberRow | null>(null);
  const [banReason, setBanReason] = useState("");

  async function load() {
    const [mRes, bRes] = await Promise.all([
      apiRequest<MemberRow[]>("/agency/participants"),
      apiRequest<BanRow[]>("/agency/bans"),
    ]);
    if (mRes.ok && mRes.data) setMembers(mRes.data);
    else setError(mRes.errorMessage ?? "Unable to load participants.");
    if (bRes.ok && bRes.data) setBans(bRes.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleRemove(memberId: string) {
    setError(null);
    setNotice(null);
    const res = await apiRequest(`/agency/participants/${memberId}`, { method: "DELETE" });
    if (!res.ok) setError(res.errorMessage ?? "Failed to remove participant.");
    else {
      setNotice("Creator removed from campaign.");
      await load();
    }
  }

  async function handleConfirmBan() {
    if (!banTarget) return;
    setError(null);
    setNotice(null);
    const res = await apiRequest(`/agency/creators/${banTarget.creator_user_id}/ban`, {
      method: "POST",
      body: JSON.stringify({ reason: banReason.trim() || "Restricted by agency." }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Ban failed.");
    else {
      setNotice("Creator banned from your agency's campaigns.");
      setBanTarget(null);
      setBanReason("");
      await load();
    }
  }

  async function handleUnban(creatorUserId: string) {
    setError(null);
    setNotice(null);
    const res = await apiRequest(`/agency/creators/${creatorUserId}/ban`, { method: "DELETE" });
    if (!res.ok) setError(res.errorMessage ?? "Failed to lift ban.");
    else {
      setNotice("Creator ban lifted for your agency.");
      await load();
    }
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Participants and restrictions" navItems={AGENCY_NAV} activePath="/agency/participants">
      <div className="space-y-6">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {notice ? <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">{notice}</p> : null}

        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">Accepted participants</h2>
          {!members ? (
            <LoadingState />
          ) : members.length === 0 ? (
            <EmptyState title="No accepted creators yet" description="Participation records are created transactionally when you accept an application." />
          ) : (
            <div tabIndex={0} role="region" aria-label="Accepted participants" className="slash-table-wrapper">
              <table className="slash-table text-sm">
                <thead>
                  <tr>
                    <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Creator</th>
                    <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Campaign</th>
                    <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Status</th>
                    <th className="border-b border-border px-4 py-3 text-xs font-semibold uppercase text-muted">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.id}>
                      <th scope="row" className="border-b border-border px-4 py-3 font-medium">
                        {m.creator_display_name ?? "Creator"}
                      </th>
                      <td data-label="Campaign" className="border-b border-border px-4 py-3">{m.campaign_title}</td>
                      <td data-label="Status" className="border-b border-border px-4 py-3">
                        <StatusIndicator label={m.status} tone={m.status === "active" ? "success" : "danger"} />
                      </td>
                      <td data-label="Actions" className="border-b border-border px-4 py-3">
                        {m.status === "active" ? (
                          <div className="flex flex-wrap gap-2">
                            <Button size="sm" variant="secondary" onClick={() => handleRemove(m.id)}>Remove</Button>
                            <Button size="sm" variant="danger" onClick={() => setBanTarget(m)}>Ban from agency</Button>
                          </div>
                        ) : (
                          <span className="text-xs text-muted">Removed</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-ink">Banned creators (this agency only)</h2>
          <p className="text-xs text-muted">
            Banning a creator prevents them from applying to or participating in your agency&apos;s campaigns. It does not restrict their access to other agencies.
          </p>
          {!bans || bans.length === 0 ? (
            <p className="rounded-card border border-border bg-surface p-4 text-sm text-muted">No creators are currently banned by your agency.</p>
          ) : (
            <div className="space-y-2">
              {bans.map((b) => (
                <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4">
                  <div>
                    <p className="text-sm font-medium text-ink">{b.creator_display_name ?? "Creator"}</p>
                    <p className="text-xs text-muted">{b.reason}</p>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => handleUnban(b.creator_user_id)}>
                    Unban
                  </Button>
                </div>
              ))}
            </div>
          )}
        </section>

        <Modal
          open={Boolean(banTarget)}
          onClose={() => setBanTarget(null)}
          title={banTarget ? `Ban ${banTarget.creator_display_name ?? "creator"} from your agency` : "Ban creator"}
          footer={
            <>
              <Button variant="secondary" onClick={() => setBanTarget(null)}>Cancel</Button>
              <Button variant="danger" onClick={handleConfirmBan}>Confirm ban</Button>
            </>
          }
        >
          <div className="space-y-3">
            <p className="text-sm text-muted">
              This removes active participations and blocks future applications to your organization&apos;s campaigns only.
            </p>
            <FormField id="ban-reason" label="Reason" required>
              <Textarea id="ban-reason" required minLength={5} value={banReason} onChange={(e) => setBanReason(e.target.value)} />
            </FormField>
          </div>
        </Modal>
      </div>
    </WorkspaceShell>
  );
}
