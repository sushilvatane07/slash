"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { Button } from "@/components/ui/Button";
import { FormField, Input, Select, Textarea } from "@/components/ui/FormControls";
import { apiRequest } from "@/lib/auth-client";

const AGENCY_NAV = [
  { href: "/agency/campaigns", label: "Campaigns" },
  { href: "/agency/campaigns/new", label: "New campaign" },
  { href: "/onboarding", label: "Organization" },
];

export default function NewAgencyCampaignPage() {
  const [error, setError] = useState<string | null>(null);
  const [createdId, setCreatedId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setCreatedId(null);
    const form = new FormData(event.currentTarget);

    const payload = {
      title: String(form.get("title") ?? ""),
      description: String(form.get("description") ?? ""),
      objective: String(form.get("objective") ?? ""),
      platform: String(form.get("platform") ?? "youtube"),
      content_type: String(form.get("content_type") ?? "video"),
      target_audience: String(form.get("target_audience") ?? ""),
      category: String(form.get("category") ?? ""),
      required_deliverables: String(form.get("required_deliverables") ?? ""),
      creator_eligibility: String(form.get("creator_eligibility") ?? ""),
      content_guidelines: String(form.get("content_guidelines") ?? ""),
      compensation_type: String(form.get("compensation_type") ?? "unpaid"),
      compensation_amount: form.get("compensation_amount") ? String(form.get("compensation_amount")) : null,
      currency: form.get("currency") ? String(form.get("currency")) : null,
      max_creator_slots: Number(form.get("max_creator_slots") ?? 1),
      applications_open_at: new Date(String(form.get("applications_open_at") ?? "")).toISOString(),
      application_deadline: new Date(String(form.get("application_deadline") ?? "")).toISOString(),
      campaign_start_at: new Date(String(form.get("campaign_start_at") ?? "")).toISOString(),
      campaign_end_at: new Date(String(form.get("campaign_end_at") ?? "")).toISOString(),
      submission_deadline: new Date(String(form.get("submission_deadline") ?? "")).toISOString(),
    };

    setSubmitting(true);
    const res = await apiRequest<{ id: string }>("/agency/campaigns", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setSubmitting(false);

    if (!res.ok || !res.data) {
      setError(res.errorMessage ?? "Unable to create campaign draft.");
      return;
    }
    setCreatedId(res.data.id);
  }

  return (
    <WorkspaceShell
      workspaceLabel="Agency Workspace"
      title="New draft campaign"
      navItems={AGENCY_NAV}
      activePath="/agency/campaigns/new"
    >
      <form onSubmit={handleSubmit} className="max-w-3xl space-y-4 rounded-card border border-border bg-surface p-6">
        {error ? (
          <div role="alert" className="rounded-control border border-danger/30 bg-danger-subtle px-3 py-2 text-sm text-danger">
            {error}
          </div>
        ) : null}
        {createdId ? (
          <div role="status" className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success">
            Draft campaign created. ID: {createdId}{" "}
            <Link href="/agency/campaigns" className="underline">
              Return to campaigns
            </Link>
          </div>
        ) : null}

        <FormField id="c-title" label="Campaign title" required>
          <Input id="c-title" name="title" required minLength={4} />
        </FormField>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="c-platform" label="Platform" required>
            <Select id="c-platform" name="platform" defaultValue="youtube">
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
              <option value="multi">Multi-platform</option>
            </Select>
          </FormField>
          <FormField id="c-category" label="Category" required>
            <Input id="c-category" name="category" required />
          </FormField>
        </div>

        <FormField id="c-objective" label="Objective" required>
          <Input id="c-objective" name="objective" required minLength={4} />
        </FormField>

        <FormField id="c-description" label="Description" required>
          <Textarea id="c-description" name="description" required minLength={20} />
        </FormField>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="c-content-type" label="Content type" required>
            <Input id="c-content-type" name="content_type" defaultValue="video" required />
          </FormField>
          <FormField id="c-slots" label="Max creator slots" required>
            <Input id="c-slots" name="max_creator_slots" type="number" min={1} defaultValue={5} required />
          </FormField>
        </div>

        <FormField id="c-audience" label="Target audience" required>
          <Input id="c-audience" name="target_audience" required />
        </FormField>

        <FormField id="c-deliverables" label="Required deliverables" required>
          <Textarea id="c-deliverables" name="required_deliverables" required />
        </FormField>

        <FormField id="c-eligibility" label="Creator eligibility" required>
          <Textarea id="c-eligibility" name="creator_eligibility" required />
        </FormField>

        <FormField id="c-guidelines" label="Content guidelines" required>
          <Textarea id="c-guidelines" name="content_guidelines" required />
        </FormField>

        <div className="grid gap-4 sm:grid-cols-3">
          <FormField id="c-comp-type" label="Compensation type" required>
            <Select id="c-comp-type" name="compensation_type" defaultValue="unpaid">
              <option value="unpaid">Unpaid</option>
              <option value="product_or_gifted">Product or gifted</option>
              <option value="performance_based">Performance-based</option>
              <option value="fixed">Fixed</option>
            </Select>
          </FormField>
          <FormField id="c-comp-amount" label="Amount (if fixed)">
            <Input id="c-comp-amount" name="compensation_amount" type="number" step="0.01" min={0} />
          </FormField>
          <FormField id="c-currency" label="Currency (3-letter ISO)">
            <Input id="c-currency" name="currency" maxLength={3} />
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="c-open" label="Applications open" required>
            <Input id="c-open" name="applications_open_at" type="datetime-local" required />
          </FormField>
          <FormField id="c-app-dl" label="Application deadline" required>
            <Input id="c-app-dl" name="application_deadline" type="datetime-local" required />
          </FormField>
          <FormField id="c-start" label="Campaign start" required>
            <Input id="c-start" name="campaign_start_at" type="datetime-local" required />
          </FormField>
          <FormField id="c-end" label="Campaign end" required>
            <Input id="c-end" name="campaign_end_at" type="datetime-local" required />
          </FormField>
          <FormField id="c-sub-dl" label="Submission deadline" required>
            <Input id="c-sub-dl" name="submission_deadline" type="datetime-local" required />
          </FormField>
        </div>

        <div className="pt-2">
          <Button type="submit" disabled={submitting}>
            {submitting ? "Saving draft..." : "Save draft campaign"}
          </Button>
        </div>
      </form>
    </WorkspaceShell>
  );
}
