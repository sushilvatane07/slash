"use client";

import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Select } from "@/components/ui/FormControls";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface SocialItem {
  id: string;
  platform: string;
  platform_account_id: string;
  handle: string | null;
  authorization_status: string;
  bio_verification_code: string | null;
  bio_verification_status: string;
  bio_verified_at: string | null;
  can_edit_bio_freely: boolean;
}

export default function CreatorSocialAccountsPage() {
  const [items, setItems] = useState<SocialItem[] | null>(null);
  const [platform, setPlatform] = useState("youtube");
  const [accountId, setAccountId] = useState("");
  const [handle, setHandle] = useState("");
  const [channelUrl, setChannelUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [verifyCodes, setVerifyCodes] = useState<Record<string, string>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);

  async function load() {
    const res = await apiRequest<SocialItem[]>("/creator/social-accounts");
    if (res.ok && res.data) setItems(res.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleAdd(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    const res = await apiRequest<SocialItem>("/creator/social-accounts", {
      method: "POST",
      body: JSON.stringify({
        platform,
        platform_account_id: accountId,
        handle: handle || null,
        channel_url: channelUrl || null,
      }),
    });
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to register social account.");
      return;
    }
    setNotice(
      res.data.bio_verification_code
        ? `Account added. Paste code ${res.data.bio_verification_code} into your bio, then click Verify bio. After verification, you may freely edit your bio.`
        : "Account added.",
    );
    setAccountId("");
    setHandle("");
    setChannelUrl("");
    await load();
  }

  async function handleCopyCode(id: string, code: string) {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedId(id);
      setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 2000);
    } catch {
      setNotice(`Copy manually: ${code}`);
    }
  }

  async function handleVerifyBio(id: string) {
    setError(null);
    setNotice(null);
    const enteredCode = verifyCodes[id]?.trim();
    const res = await apiRequest<{ message?: string; bio_verification_status: string }>(
      `/creator/social-accounts/${id}/verify-bio`,
      {
        method: "POST",
        body: JSON.stringify({ code: enteredCode || null }),
      },
    );
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Verification request failed.");
      return;
    }
    setNotice(res.data.message ?? `Verification status: ${res.data.bio_verification_status}`);
    await load();
  }

  async function handleRemove(id: string) {
    setError(null);
    setNotice(null);
    await apiRequest(`/creator/social-accounts/${id}`, { method: "DELETE" });
    await load();
  }

  return (
    <WorkspaceShell workspaceLabel="Creator Workspace" title="Social accounts" navItems={CREATOR_NAV} activePath="/creator/social-accounts">
      <div className="space-y-6">
        <p className="rounded-control border border-border bg-surface p-4 text-sm text-muted">
          When you add an account, SLASH generates a unique verification code. Paste it temporarily into your channel bio and run verification. Once verified, you can remove the code and edit your bio freely.
        </p>

        {error ? <p role="alert" className="rounded-control border border-danger/30 bg-danger-subtle px-3 py-2 text-sm text-danger">{error}</p> : null}
        {notice ? <p role="status" className="rounded-control border border-accent/30 bg-accent-subtle px-3 py-2 text-sm text-ink">{notice}</p> : null}

        <form onSubmit={handleAdd} className="max-w-xl space-y-4 rounded-card border border-border bg-surface p-6">
          <h2 className="text-sm font-semibold text-ink">Add social channel record</h2>
          <FormField id="sa-platform" label="Platform" required>
            <Select id="sa-platform" value={platform} onChange={(e) => setPlatform(e.target.value)}>
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
            </Select>
          </FormField>
          <FormField id="sa-id" label="Platform account or channel ID" required helperText="For YouTube, use your channel ID (UC...) or @handle.">
            <Input id="sa-id" required value={accountId} onChange={(e) => setAccountId(e.target.value)} />
          </FormField>
          <FormField id="sa-handle" label="Handle">
            <Input id="sa-handle" value={handle} onChange={(e) => setHandle(e.target.value)} />
          </FormField>
          <FormField id="sa-url" label="Channel URL">
            <Input id="sa-url" type="url" value={channelUrl} onChange={(e) => setChannelUrl(e.target.value)} />
          </FormField>
          <Button type="submit">Add channel and generate code</Button>
        </form>

        {!items ? (
          <LoadingState />
        ) : items.length === 0 ? (
          <EmptyState title="No social channels registered" description="Add a channel to receive a bio verification code." />
        ) : (
          <div className="space-y-3">
            {items.map((item) => (
              <div key={item.id} className="space-y-3 rounded-card border border-border bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-semibold uppercase text-ink">
                      {item.platform} {item.handle ?? ""}
                    </p>
                    <p className="text-xs text-muted">{item.platform_account_id}</p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusIndicator
                      label={`Bio: ${item.bio_verification_status}`}
                      tone={item.bio_verification_status === "verified" ? "success" : "warning"}
                    />
                    <StatusIndicator label={`API: ${item.authorization_status}`} tone="neutral" />
                  </div>
                </div>

                {item.bio_verification_status === "verified" ? (
                  <p className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-xs text-success">
                    Ownership verified{item.bio_verified_at ? ` on ${item.bio_verified_at.slice(0, 10)}` : ""}. You can now remove the verification code and edit your bio freely.
                  </p>
                ) : item.bio_verification_code ? (
                  <div className="space-y-2 rounded-control border border-border bg-canvas px-3 py-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="text-muted">Paste anywhere in your bio: </span>
                        <code className="select-all font-mono font-semibold text-ink">
                          {item.bio_verification_code}
                        </code>
                      </div>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => handleCopyCode(item.id, item.bio_verification_code!)}
                      >
                        {copiedId === item.id ? "Copied" : "Copy code"}
                      </Button>
                    </div>
                    <p className="text-muted">
                      Works at the start, middle, or end of your bio (case and extra spaces ignored).
                    </p>
                    <Input
                      aria-label="Confirm verification code (optional)"
                      placeholder="Optional: paste verification code to confirm before checking"
                      value={verifyCodes[item.id] ?? ""}
                      onChange={(e) =>
                        setVerifyCodes((prev) => ({ ...prev, [item.id]: e.target.value }))
                      }
                    />
                  </div>
                ) : null}

                <div className="flex flex-wrap gap-2">
                  {item.bio_verification_status !== "verified" ? (
                    <Button size="sm" onClick={() => handleVerifyBio(item.id)}>
                      Verify bio
                    </Button>
                  ) : null}
                  <Button size="sm" variant="secondary" onClick={() => handleRemove(item.id)}>
                    Remove
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </WorkspaceShell>
  );
}
