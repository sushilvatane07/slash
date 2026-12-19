"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { Checkbox, FormField, Input } from "@/components/ui/FormControls";
import { PasswordField } from "@/components/ui/PasswordField";
import { apiRequest, type AuthSessionPayload } from "@/lib/auth-client";

export default function RegisterPage() {
  const router = useRouter();
  const [role, setRole] = useState<"creator" | "agency">("creator");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [adultConfirmed, setAdultConfirmed] = useState(false);
  const [policyAccepted, setPolicyAccepted] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);

    if (!adultConfirmed) {
      setError("Registration is restricted to adults aged 18 or above.");
      return;
    }
    if (!policyAccepted) {
      setError("Please acknowledge the Privacy Policy and Terms and Conditions.");
      return;
    }

    setSubmitting(true);
    const result = await apiRequest<AuthSessionPayload>("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
        role,
        confirmed_adult_18_plus: adultConfirmed,
        policy_acknowledged: policyAccepted,
        policy_version: "draft-v1",
      }),
    });
    setSubmitting(false);

    if (!result.ok || !result.data) {
      setError(result.errorMessage ?? "Registration failed.");
      return;
    }

    if (result.data.verification_email_status === "unconfigured") {
      setNotice(
        "Account created. Email delivery is currently unconfigured in this environment, so no verification email was sent.",
      );
    }

    router.push("/onboarding");
    router.refresh();
  }

  return (
    <AuthLayoutShell
      title="Create account"
      subtitle="Register as a creator or agency."
      footer={
        <p>
          Already registered?{" "}
          <Link href="/login" className="font-medium text-accent hover:underline">
            Sign in
          </Link>
        </p>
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
        {notice ? (
          <div
            role="status"
            className="rounded-control border border-warning/30 bg-warning-subtle px-3 py-2 text-sm text-warning"
          >
            {notice}
          </div>
        ) : null}

        <fieldset className="space-y-2">
          <legend className="text-sm font-medium text-ink">Account type</legend>
          <div className="grid grid-cols-2 gap-2">
            <label
              className={
                role === "creator"
                  ? "flex min-h-[44px] cursor-pointer items-center gap-2 rounded-control border border-accent bg-accent-subtle px-3 py-2 text-sm font-medium text-ink"
                  : "flex min-h-[44px] cursor-pointer items-center gap-2 rounded-control border border-border-strong bg-surface px-3 py-2 text-sm font-medium text-muted"
              }
            >
              <input
                type="radio"
                name="role"
                value="creator"
                checked={role === "creator"}
                onChange={() => setRole("creator")}
                className="accent-accent"
              />
              Creator
            </label>
            <label
              className={
                role === "agency"
                  ? "flex min-h-[44px] cursor-pointer items-center gap-2 rounded-control border border-accent bg-accent-subtle px-3 py-2 text-sm font-medium text-ink"
                  : "flex min-h-[44px] cursor-pointer items-center gap-2 rounded-control border border-border-strong bg-surface px-3 py-2 text-sm font-medium text-muted"
              }
            >
              <input
                type="radio"
                name="role"
                value="agency"
                checked={role === "agency"}
                onChange={() => setRole("agency")}
                className="accent-accent"
              />
              Agency
            </label>
          </div>
        </fieldset>

        <FormField id="reg-email" label="Email" required>
          <Input
            id="reg-email"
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

        <PasswordField
          id="reg-password"
          name="password"
          label="Password"
          autoComplete="new-password"
          minLength={10}
          helperText="Minimum 10 characters."
          value={password}
          onChange={setPassword}
        />

        <div className="space-y-1 border-t border-border pt-3">
          <Checkbox
            id="confirm-adult"
            name="confirmed_adult_18_plus"
            checked={adultConfirmed}
            onChange={(e) => setAdultConfirmed(e.target.checked)}
            required
            label="I confirm that I am aged 18 or older."
          />
          <Checkbox
            id="acknowledge-policy"
            name="policy_acknowledged"
            checked={policyAccepted}
            onChange={(e) => setPolicyAccepted(e.target.checked)}
            required
            label={
              <span>
                I acknowledge the{" "}
                <Link href="/privacy-policy" className="text-accent underline">
                  Privacy Policy
                </Link>{" "}
                and{" "}
                <Link href="/terms-and-conditions" className="text-accent underline">
                  Terms and Conditions
                </Link>{" "}
                (draft pending legal approval).
              </span>
            }
          />
        </div>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Creating account..." : "Create account"}
        </Button>
      </form>
    </AuthLayoutShell>
  );
}
