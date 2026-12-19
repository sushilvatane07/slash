"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/Button";
import { FormField, Textarea } from "@/components/ui/FormControls";
import { apiRequest } from "@/lib/auth-client";

export function ApplyToCampaignForm({ campaignId }: { campaignId: string }) {
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    const res = await apiRequest(`/campaigns/${campaignId}/applications`, {
      method: "POST",
      body: JSON.stringify({ message }),
    });
    setSubmitting(false);
    if (!res.ok) {
      setError(res.errorMessage ?? "Unable to submit application.");
      return;
    }
    setSubmitted(true);
  }

  if (submitted) {
    return (
      <div role="status" className="space-y-2 rounded-control border border-success/30 bg-success-subtle p-3 text-sm text-success">
        <p>Application submitted for agency review.</p>
        <Link href="/creator/applications" className="font-medium underline">
          View my applications
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 border-t border-border pt-3">
      {error ? (
        <p role="alert" className="rounded-control border border-danger/30 bg-danger-subtle px-2 py-1.5 text-xs text-danger">
          {error}
        </p>
      ) : null}
      <FormField id="apply-message" label="Application message" required helperText="Minimum 10 characters.">
        <Textarea
          id="apply-message"
          name="message"
          required
          minLength={10}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
        />
      </FormField>
      <Button type="submit" className="w-full" disabled={submitting}>
        {submitting ? "Submitting..." : "Submit application"}
      </Button>
    </form>
  );
}
