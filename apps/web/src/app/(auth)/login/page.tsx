"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/FormControls";
import { PasswordField } from "@/components/ui/PasswordField";
import { API_BASE_URL } from "@/lib/api-client";
import { apiRequest, type AuthSessionPayload } from "@/lib/auth-client";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);

  useEffect(() => {
    apiRequest<{ enabled: boolean }>("/auth/google/status").then((res) => {
      if (res.ok && res.data?.enabled) {
        setGoogleEnabled(true);
      }
    });
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);

    const result = await apiRequest<AuthSessionPayload>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setSubmitting(false);

    if (!result.ok || !result.data) {
      setError(result.errorMessage ?? "Sign in failed.");
      return;
    }

    const user = result.data.user;
    if (!user.onboarding_completed && user.role !== "admin") {
      router.push("/onboarding");
    } else if (user.role === "admin") {
      router.push("/admin/dashboard");
    } else if (user.role === "agency") {
      router.push("/agency/dashboard");
    } else {
      router.push("/creator/dashboard");
    }
    router.refresh();
  }

  return (
    <AuthLayoutShell
      title="Sign in"
      subtitle="Access your SLASH account."
      footer={
        <div className="flex flex-col gap-2">
          <Link href="/forgot-password" className="text-accent hover:underline">
            Forgot password
          </Link>
          <p>
            Need an account?{" "}
            <Link href="/register" className="font-medium text-accent hover:underline">
              Register
            </Link>
          </p>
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

        <FormField id="login-email" label="Email" required>
          <Input
            id="login-email"
            name="email"
            type="email"
            autoComplete="username"
            autoCorrect="off"
            autoCapitalize="none"
            spellCheck={false}
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </FormField>

        <PasswordField
          id="login-password"
          name="password"
          label="Password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign in"}
        </Button>

        <div className="border-t border-border pt-4">
          {googleEnabled ? (
            <a
              href={`${API_BASE_URL}/auth/google/login`}
              className="inline-flex min-h-[44px] w-full items-center justify-center rounded-control border border-border-strong bg-surface px-4 py-2 text-sm font-medium text-ink hover:bg-canvas"
            >
              Continue with Google
            </a>
          ) : (
            <p className="text-center text-xs text-muted">
              Google sign-in is unavailable until OAuth 2.0 client credentials are configured.
            </p>
          )}
        </div>
      </form>
    </AuthLayoutShell>
  );
}
