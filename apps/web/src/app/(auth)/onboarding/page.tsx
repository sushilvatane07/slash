"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { AuthLayoutShell } from "@/components/layout/AuthLayoutShell";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest, type UserSummary } from "@/lib/auth-client";

export default function OnboardingPage() {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Creator fields
  const [displayName, setDisplayName] = useState("");
  const [bio, setBio] = useState("");
  const [countryCode, setCountryCode] = useState("");
  const [nichesText, setNichesText] = useState("");

  // Agency fields
  const [legalName, setLegalName] = useState("");
  const [website, setWebsite] = useState("");
  const [businessEmail, setBusinessEmail] = useState("");
  const [contactPerson, setContactPerson] = useState("");
  const [description, setDescription] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      const res = await apiRequest<UserSummary>("/auth/me");
      if (!active) return;
      if (res.ok && res.data) {
        setUser(res.data);
        if (res.data.creator_profile) {
          setDisplayName(res.data.creator_profile.display_name);
          setBio(res.data.creator_profile.bio ?? "");
          setCountryCode(res.data.creator_profile.country_code ?? "");
          setNichesText(res.data.creator_profile.niches.join(", "));
        }
        if (res.data.organization) {
          setLegalName(res.data.organization.legal_name);
          setWebsite(res.data.organization.website ?? "");
          setBusinessEmail(res.data.organization.business_email);
          setContactPerson(res.data.organization.contact_person);
          setDescription(res.data.organization.description ?? "");
        } else {
          setBusinessEmail(res.data.email);
        }
      } else {
        setError("Sign in is required to complete onboarding.");
      }
      setLoading(false);
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  async function handleCreatorSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);

    const niches = nichesText
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    const res = await apiRequest("/creators/onboarding", {
      method: "POST",
      body: JSON.stringify({
        display_name: displayName,
        bio: bio || null,
        country_code: countryCode || null,
        niches,
      }),
    });
    setSaving(false);

    if (!res.ok) {
      setError(res.errorMessage ?? "Failed to save creator profile.");
      return;
    }
    setSuccess("Creator profile saved.");
  }

  async function handleAgencySubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);

    const res = await apiRequest("/organizations/onboarding", {
      method: "POST",
      body: JSON.stringify({
        legal_name: legalName,
        website: website || null,
        business_email: businessEmail,
        contact_person: contactPerson,
        description: description || null,
      }),
    });
    setSaving(false);

    if (!res.ok) {
      setError(res.errorMessage ?? "Failed to save organization details.");
      return;
    }
    setSuccess("Organization details submitted. Verification status is pending review.");
  }

  if (loading) {
    return (
      <AuthLayoutShell title="Onboarding">
        <LoadingState label="Loading account..." />
      </AuthLayoutShell>
    );
  }

  if (!user) {
    return (
      <AuthLayoutShell title="Onboarding" subtitle="Authentication required.">
        <p className="text-sm text-muted">{error}</p>
        <div className="mt-4">
          <Link
            href="/login"
            className="inline-flex min-h-[44px] items-center justify-center rounded-control border border-accent bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover"
          >
            Sign in
          </Link>
        </div>
      </AuthLayoutShell>
    );
  }

  return (
    <AuthLayoutShell
      title={user.role === "agency" ? "Agency onboarding" : "Creator onboarding"}
      subtitle={
        user.role === "agency"
          ? "Only verified agencies can publish campaigns."
          : "Complete your creator profile to prepare for campaign applications."
      }
      footer={
        <Link href="/" className="text-accent hover:underline">
          Return to home
        </Link>
      }
    >
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <StatusIndicator
          label={user.email_verified ? "Email verified" : "Email unverified"}
          tone={user.email_verified ? "success" : "warning"}
        />
        {user.organization ? (
          <StatusIndicator
            label={`Agency: ${user.organization.verification_status}`}
            tone={user.organization.verification_status === "verified" ? "success" : "warning"}
          />
        ) : null}
      </div>

      {error ? (
        <div
          role="alert"
          className="mb-4 rounded-control border border-danger/30 bg-danger-subtle px-3 py-2 text-sm text-danger"
        >
          {error}
        </div>
      ) : null}
      {success ? (
        <div
          role="status"
          className="mb-4 rounded-control border border-success/30 bg-success-subtle px-3 py-2 text-sm text-success"
        >
          {success}
        </div>
      ) : null}

      {user.role === "creator" ? (
        <form onSubmit={handleCreatorSubmit} className="space-y-4">
          <FormField id="display-name" label="Display name" required>
            <Input
              id="display-name"
              name="display_name"
              required
              minLength={2}
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
          </FormField>

          <FormField id="country-code" label="Country code" helperText="Two-letter ISO code, e.g. IN or US.">
            <Input
              id="country-code"
              name="country_code"
              maxLength={2}
              value={countryCode}
              onChange={(e) => setCountryCode(e.target.value.toUpperCase())}
            />
          </FormField>

          <FormField id="niches" label="Content niches" helperText="Comma-separated list.">
            <Input
              id="niches"
              name="niches"
              value={nichesText}
              onChange={(e) => setNichesText(e.target.value)}
            />
          </FormField>

          <FormField id="bio" label="Biography">
            <Textarea id="bio" name="bio" value={bio} onChange={(e) => setBio(e.target.value)} />
          </FormField>

          <Button type="submit" className="w-full" disabled={saving}>
            {saving ? "Saving..." : "Save creator profile"}
          </Button>
        </form>
      ) : user.role === "agency" ? (
        <form onSubmit={handleAgencySubmit} className="space-y-4">
          <FormField id="legal-name" label="Registered legal name" required>
            <Input
              id="legal-name"
              name="legal_name"
              required
              minLength={2}
              value={legalName}
              onChange={(e) => setLegalName(e.target.value)}
            />
          </FormField>

          <FormField id="business-email" label="Business email" required>
            <Input
              id="business-email"
              name="business_email"
              type="email"
              required
              value={businessEmail}
              onChange={(e) => setBusinessEmail(e.target.value)}
            />
          </FormField>

          <FormField id="contact-person" label="Contact person" required>
            <Input
              id="contact-person"
              name="contact_person"
              required
              value={contactPerson}
              onChange={(e) => setContactPerson(e.target.value)}
            />
          </FormField>

          <FormField id="website" label="Website" helperText="Include https://">
            <Input
              id="website"
              name="website"
              type="url"
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
            />
          </FormField>

          <FormField id="description" label="Organization description">
            <Textarea
              id="description"
              name="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </FormField>

          <Button type="submit" className="w-full" disabled={saving}>
            {saving ? "Submitting..." : "Submit for verification"}
          </Button>
        </form>
      ) : (
        <p className="text-sm text-muted">Administrator accounts do not require onboarding.</p>
      )}
    </AuthLayoutShell>
  );
}
