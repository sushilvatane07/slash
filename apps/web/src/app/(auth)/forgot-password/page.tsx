"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormControls";
import { apiRequest } from "@/lib/auth-client";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [deliveryNote, setDeliveryNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setDeliveryNote(null);
    setSubmitting(true);

    const result = await apiRequest<{ message: string; email_delivery_status: string }>(
      "/auth/forgot-password",
      {
        method: "POST",
        body: JSON.stringify({ email }),
      },
    );
    setSubmitting(false);

    if (!result.ok || !result.data) {
      setError(result.errorMessage ?? "Request failed.");
      return;
    }

    setMessage(result.data.message);
    if (result.data.email_delivery_status === "unconfigured") {
      setDeliveryNote("Note: transactional email delivery is not configured in this environment.");
    }
  }

  return (
    <AuthLayoutShell
      title="Reset password"
      subtitle="Request a password reset token for your account."
      footer={
        <div className="flex flex-col gap-2">
          <Link href="/reset-password" className="text-accent hover:underline">
            Already have a reset token
          </Link>
          <Link href="/login" className="text-accent hover:underline">
            Return to sign in
          </Link>
        </div>
      }
    >
      <form onSubmit={handleSubmit} method="POST" className="space-y-4">
        {error ? (
          <div
            role="alert"
            className="rounded-control border border-danger/30 bg-danger-subtle px-3 py-2 text-sm text-danger"
          >
            {error}
          </div>
        ) : null}
        {message ? (
          <div
            role="status"
            className="rounded-control border border-accent/25 bg-accent-subtle px-3 py-2 text-sm text-ink"
          >
            <p>{message}</p>
            {deliveryNote ? <p className="mt-1 text-xs text-muted">{deliveryNote}</p> : null}
          </div>
        ) : null}

        <FormField id="forgot-email" label="Email" required>
          <Input
            id="forgot-email"
            name="email"
            type="email"
            autoComplete="email"
            autoCorrect="off"
            autoCapitalize="none"
            spellCheck={false}
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </FormField>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Submitting..." : "Request reset"}
        </Button>
      </form>
    </AuthLayoutShell>
  );
}
