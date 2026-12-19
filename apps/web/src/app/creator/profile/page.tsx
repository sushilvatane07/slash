"use client";

import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { apiRequest, type UserSummary } from "@/lib/auth-client";

export default function CreatorProfilePage() {
  const [loading, setLoading] = useState(true);
  const [displayName, setDisplayName] = useState("");
  const [countryCode, setCountryCode] = useState("");
  const [nichesText, setNichesText] = useState("");
  const [bio, setBio] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<UserSummary>("/auth/me").then((res) => {
      if (res.ok && res.data?.creator_profile) {
        setDisplayName(res.data.creator_profile.display_name);
        setCountryCode(res.data.creator_profile.country_code ?? "");
        setNichesText(res.data.creator_profile.niches.join(", "));
        setBio(res.data.creator_profile.bio ?? "");
      }
      setLoading(false);
    });
  }, []);

  async function handleSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMsg(null);
    setError(null);
    const res = await apiRequest("/creators/me", {
      method: "PATCH",
      body: JSON.stringify({
        display_name: displayName,
        country_code: countryCode || null,
        niches: nichesText.split(",").map((s) => s.trim()).filter(Boolean),
        bio: bio || null,
      }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Unable to save profile.");
      return;
    }
    setMsg("Creator profile updated.");
  }

  return (
    <WorkspaceShell workspaceLabel="Creator Workspace" title="Profile" navItems={CREATOR_NAV} activePath="/creator/profile">
      {loading ? (
        <LoadingState />
      ) : (
        <form onSubmit={handleSave} className="max-w-xl space-y-4 rounded-card border border-border bg-surface p-6">
          {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
          {msg ? <p role="status" className="text-sm text-success">{msg}</p> : null}
          <FormField id="p-name" label="Display name" required>
            <Input id="p-name" required value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
          </FormField>
          <FormField id="p-country" label="Country code">
            <Input id="p-country" maxLength={2} value={countryCode} onChange={(e) => setCountryCode(e.target.value.toUpperCase())} />
          </FormField>
          <FormField id="p-niches" label="Content niches" helperText="Comma-separated">
            <Input id="p-niches" value={nichesText} onChange={(e) => setNichesText(e.target.value)} />
          </FormField>
          <FormField id="p-bio" label="Biography">
            <Textarea id="p-bio" value={bio} onChange={(e) => setBio(e.target.value)} />
          </FormField>
          <Button type="submit">Save changes</Button>
        </form>
      )}
    </WorkspaceShell>
  );
}
