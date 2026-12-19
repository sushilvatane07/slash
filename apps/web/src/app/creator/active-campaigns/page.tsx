"use client";

import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { CREATOR_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { Modal } from "@/components/ui/Modal";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest } from "@/lib/auth-client";

interface MemberItem {
  id: string;
  campaign_title: string;
  organization_name: string;
  status: string;
  joined_at: string;
}

export default function CreatorActiveCampaignsPage() {
  const [items, setItems] = useState<MemberItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [selected, setSelected] = useState<MemberItem | null>(null);
  const [videoUrl, setVideoUrl] = useState("");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    const res = await apiRequest<MemberItem[]>("/creator/active-campaigns");
    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to load active campaigns.");
      return;
    }
    setItems(res.data);
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSubmitVideo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    setError(null);
    setSuccess(null);
    setSubmitting(true);
    const res = await apiRequest("/creator/submissions", {
      method: "POST",
      body: JSON.stringify({
        campaign_member_id: selected.id,
        video_url: videoUrl,
        notes: notes || null,
      }),
    });
    setSubmitting(false);
    if (!res.ok) {
      setError(res.errorMessage ?? "Submission failed.");
      return;
    }
    setSuccess("Video URL submitted for agency review.");
    setSelected(null);
    setVideoUrl("");
    setNotes("");
  }

  return (
    <WorkspaceShell
      workspaceLabel="Creator Workspace"
      title="Active campaigns"
      navItems={CREATOR_NAV}
      activePath="/creator/active-campaigns"
    >
      <div className="space-y-4">
        {error ? <ErrorState title="Error" description={error} /> : null}
        {success ? (
          <p role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">
            {success}
          </p>
        ) : null}

        {!items && !error ? (
          <LoadingState label="Loading active campaigns..." />
        ) : items && items.length === 0 ? (
          <EmptyState
            title="No active campaigns"
            description="Campaigns appear here only after the owning agency accepts your application."
          />
        ) : items ? (
          <div className="grid gap-4 md:grid-cols-2">
            {items.map((item) => (
              <div key={item.id} className="rounded-card border border-border bg-surface p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-ink">{item.campaign_title}</h2>
                  <StatusIndicator label={item.status} tone="success" />
                </div>
                <p className="text-sm text-muted">{item.organization_name}</p>
                <p className="text-xs text-muted">Joined: {item.joined_at.slice(0, 10)}</p>
                <Button size="sm" onClick={() => setSelected(item)}>
                  Submit video URL
                </Button>
              </div>
            ))}
          </div>
        ) : null}

        <Modal
          open={Boolean(selected)}
          onClose={() => setSelected(null)}
          title={selected ? `Submit deliverable: ${selected.campaign_title}` : "Submit deliverable"}
        >
          <form onSubmit={handleSubmitVideo} className="space-y-4">
            <FormField
              id="video-url"
              label="Published video URL"
              required
              helperText="YouTube, Instagram Reels, or TikTok canonical link."
            >
              <Input
                id="video-url"
                name="video_url"
                type="url"
                required
                value={videoUrl}
                onChange={(e) => setVideoUrl(e.target.value)}
              />
            </FormField>
            <FormField id="video-notes" label="Notes">
              <Textarea
                id="video-notes"
                name="notes"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </FormField>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setSelected(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={submitting}>
                {submitting ? "Submitting..." : "Submit URL"}
              </Button>
            </div>
          </form>
        </Modal>
      </div>
    </WorkspaceShell>
  );
}
