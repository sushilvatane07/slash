"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormControls";
import { apiRequest } from "@/lib/auth-client";

export default function VerifyEmailPage() {
  const [token, setToken] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setStatusMessage(null);
    setSubmitting(true);

    const result = await apiRequest<{ message: string }>("/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token: token.trim() }),
    });
    setSubmitting(false);

    if (!result.ok) {
      setError(result.errorMessage ?? "Verification failed.");
      return;
    }
    setStatusMessage("Email address verified.");
  }

  return (
    <AuthLayoutShell
      title="Verify email"
      subtitle="Enter the verification token sent to your email address."
      footer={
        <Link href="/login" className="text-accent hover:underline">
          Return to sign in
        </Link>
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
        {statusMessage ? (
          <div
            role="status"
            className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success"
          >
            {statusMessage}
          </div>
        ) : null}

        <FormField id="verify-token" label="Verification token" required>
          <Input
            id="verify-token"
            name="token"
            type="text"
            autoCorrect="off"
            autoCapitalize="none"
            spellCheck={false}
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
        </FormField>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Verifying..." : "Verify email"}
        </Button>
      </form>
    </AuthLayoutShell>
  );
}
