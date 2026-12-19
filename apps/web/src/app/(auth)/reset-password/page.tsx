"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormControls";
import { PasswordField } from "@/components/ui/PasswordField";
import { apiRequest } from "@/lib/auth-client";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);

    const result = await apiRequest<{ message: string }>("/auth/reset-password", {
      method: "POST",
      body: JSON.stringify({ token: token.trim(), new_password: newPassword }),
    });
    setSubmitting(false);

    if (!result.ok) {
      setError(result.errorMessage ?? "Unable to reset password.");
      return;
    }
    setMessage("Password updated. You can now sign in with your new password.");
  }

  return (
    <AuthLayoutShell
      title="Set new password"
      subtitle="Submit your one-time reset token and choose a new password."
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
        {message ? (
          <div
            role="status"
            className="rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success"
          >
            {message}
          </div>
        ) : null}

        <FormField id="reset-token" label="Reset token" required>
          <Input
            id="reset-token"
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

        <PasswordField
          id="new-password"
          name="new_password"
          label="New password"
          autoComplete="new-password"
          minLength={10}
          helperText="Minimum 10 characters."
          value={newPassword}
          onChange={setNewPassword}
        />

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Updating password..." : "Update password"}
        </Button>
      </form>
    </AuthLayoutShell>
  );
}
