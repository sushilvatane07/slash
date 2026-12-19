"use client";

import { useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { PasswordField } from "@/components/ui/PasswordField";
import { apiRequest } from "@/lib/auth-client";

export default function CreatorSettingsPage() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dataMsg, setDataMsg] = useState<string | null>(null);

  async function handlePassword(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMsg(null);
    setError(null);
    const res = await apiRequest("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Unable to update password.");
      return;
    }
    setCurrentPassword("");
    setNewPassword("");
    setMsg("Password updated.");
  }

  async function handleDataRequest(type: "access" | "deletion") {
    setDataMsg(null);
    const res = await apiRequest("/data-requests", {
      method: "POST",
      body: JSON.stringify({ request_type: type }),
    });
    setDataMsg(res.ok ? `Submitted ${type} request for review.` : (res.errorMessage ?? "Request failed."));
  }

  return (
    <WorkspaceShell workspaceLabel="Creator Workspace" title="Settings" navItems={CREATOR_NAV} activePath="/creator/settings">
      <div className="max-w-xl space-y-6">
        <form onSubmit={handlePassword} className="space-y-4 rounded-card border border-border bg-surface p-6">
          <h2 className="text-sm font-semibold text-ink">Change password</h2>
          {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
          {msg ? <p role="status" className="text-sm text-success">{msg}</p> : null}
          <PasswordField id="cp-current" name="current_password" label="Current password" autoComplete="current-password" value={currentPassword} onChange={setCurrentPassword} />
          <PasswordField id="cp-new" name="new_password" label="New password" autoComplete="new-password" minLength={10} value={newPassword} onChange={setNewPassword} />
          <Button type="submit">Update password</Button>
        </form>

        <section className="space-y-3 rounded-card border border-border bg-surface p-6">
          <h2 className="text-sm font-semibold text-ink">Privacy and account data</h2>
          <p className="text-xs text-muted">Request an export of your account data or initiate account deletion review.</p>
          {dataMsg ? <p role="status" className="text-sm text-ink">{dataMsg}</p> : null}
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={() => handleDataRequest("access")}>Request data export</Button>
            <Button variant="danger" size="sm" onClick={() => handleDataRequest("deletion")}>Request account deletion</Button>
          </div>
        </section>
      </div>
    </WorkspaceShell>
  );
}
