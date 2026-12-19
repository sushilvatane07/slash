"use client";

import { useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { PasswordField } from "@/components/ui/PasswordField";
import { apiRequest } from "@/lib/auth-client";

export default function AgencySettingsPage() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handlePassword(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMsg(null);
    setError(null);
    const res = await apiRequest("/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Unable to update password.");
    else {
      setCurrentPassword("");
      setNewPassword("");
      setMsg("Password updated.");
    }
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Settings" navItems={AGENCY_NAV} activePath="/agency/settings">
      <form onSubmit={handlePassword} className="max-w-xl space-y-4 rounded-card border border-border bg-surface p-6">
        <h2 className="text-sm font-semibold text-ink">Change password</h2>
        {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
        {msg ? <p role="status" className="text-sm text-success">{msg}</p> : null}
        <PasswordField id="acp-current" name="current_password" label="Current password" autoComplete="current-password" value={currentPassword} onChange={setCurrentPassword} />
        <PasswordField id="acp-new" name="new_password" label="New password" autoComplete="new-password" minLength={10} value={newPassword} onChange={setNewPassword} />
        <Button type="submit">Update password</Button>
      </form>
    </WorkspaceShell>
  );
}
