"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { ErrorState, LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { apiRequest } from "@/lib/auth-client";

interface CampaignEditable {
  title: string;
  description: string;
  objective: string;
  required_deliverables: string;
  content_guidelines: string;
  max_creator_slots: number;
}

export default function EditAgencyCampaignPage() {
  const params = useParams<{ id: string }>();
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [objective, setObjective] = useState("");
  const [deliverables, setDeliverables] = useState("");
  const [guidelines, setGuidelines] = useState("");
  const [slots, setSlots] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<CampaignEditable>(`/agency/campaigns/${params.id}`).then((res) => {
      if (res.ok && res.data) {
        setTitle(res.data.title);
        setDescription(res.data.description);
        setObjective(res.data.objective);
        setDeliverables(res.data.required_deliverables);
        setGuidelines(res.data.content_guidelines);
        setSlots(res.data.max_creator_slots);
      } else {
        setError(res.errorMessage ?? "Unable to load campaign.");
      }
      setLoading(false);
    });
  }, [params.id]);

  async function handleSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setMsg(null);
    const res = await apiRequest(`/agency/campaigns/${params.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        title,
        description,
        objective,
        required_deliverables: deliverables,
        content_guidelines: guidelines,
        max_creator_slots: Number(slots),
      }),
    });
    if (!res.ok) {
      setError(res.errorMessage ?? "Failed to update campaign.");
      return;
    }
    setMsg("Campaign updated.");
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Edit campaign" navItems={AGENCY_NAV} activePath="/agency/campaigns">
      <div className="space-y-4">
        <Link href={`/agency/campaigns/${params.id}`} className="text-sm font-medium text-accent hover:underline">Back to campaign</Link>
        {loading ? (
          <LoadingState />
        ) : (
          <form onSubmit={handleSave} className="max-w-2xl space-y-4 rounded-card border border-border bg-surface p-6">
            {error ? <ErrorState title="Update failed" description={error} /> : null}
            {msg ? <p role="status" className="text-sm text-success">{msg}</p> : null}
            <FormField id="e-title" label="Title" required>
              <Input id="e-title" required value={title} onChange={(e) => setTitle(e.target.value)} />
            </FormField>
            <FormField id="e-obj" label="Objective" required>
              <Input id="e-obj" required value={objective} onChange={(e) => setObjective(e.target.value)} />
            </FormField>
            <FormField id="e-desc" label="Description" required>
              <Textarea id="e-desc" required value={description} onChange={(e) => setDescription(e.target.value)} />
            </FormField>
            <FormField id="e-deliv" label="Required deliverables" required>
              <Textarea id="e-deliv" required value={deliverables} onChange={(e) => setDeliverables(e.target.value)} />
            </FormField>
            <FormField id="e-guide" label="Content guidelines" required>
              <Textarea id="e-guide" required value={guidelines} onChange={(e) => setGuidelines(e.target.value)} />
            </FormField>
            <FormField id="e-slots" label="Max creator slots" required>
              <Input id="e-slots" type="number" min={1} required value={slots} onChange={(e) => setSlots(Number(e.target.value))} />
            </FormField>
            <Button type="submit">Save changes</Button>
          </form>
        )}
      </div>
    </WorkspaceShell>
  );
}
