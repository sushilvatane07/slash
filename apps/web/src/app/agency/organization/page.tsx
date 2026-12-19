"use client";

import { useEffect, useState, type FormEvent } from "react";
import { WorkspaceShell } from "@/components/layout/WorkspaceShell";
import { AGENCY_NAV } from "@/components/layout/workspace-nav";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/ui/DataStates";
import { FormField, Input, Textarea } from "@/components/ui/FormControls";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { apiRequest, type UserSummary } from "@/lib/auth-client";

export default function AgencyOrganizationPage() {
  const [loading, setLoading] = useState(true);
  const [statusLabel, setStatusLabel] = useState("unsubmitted");
  const [comment, setComment] = useState<string | null>(null);
  const [legalName, setLegalName] = useState("");
  const [businessEmail, setBusinessEmail] = useState("");
  const [contactPerson, setContactPerson] = useState("");
  const [website, setWebsite] = useState("");
  const [description, setDescription] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<UserSummary>("/auth/me").then((res) => {
      if (res.ok && res.data?.organization) {
        const o = res.data.organization;
        setStatusLabel(o.verification_status);
        setComment(o.verification_comment);
        setLegalName(o.legal_name);
        setBusinessEmail(o.business_email);
        setContactPerson(o.contact_person);
        setWebsite(o.website ?? "");
        setDescription(o.description ?? "");
      }
      setLoading(false);
    });
  }, []);

  async function handleSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMsg(null);
    setError(null);
    const res = await apiRequest("/organizations/me", {
      method: "PATCH",
      body: JSON.stringify({
        legal_name: legalName,
        business_email: businessEmail,
        contact_person: contactPerson,
        website: website || null,
        description: description || null,
      }),
    });
    if (!res.ok) setError(res.errorMessage ?? "Unable to save organization.");
    else setMsg("Organization profile updated.");
  }

  return (
    <WorkspaceShell workspaceLabel="Agency Workspace" title="Organization" navItems={AGENCY_NAV} activePath="/agency/organization">
      {loading ? (
        <LoadingState />
      ) : (
        <form onSubmit={handleSave} className="max-w-xl space-y-4 rounded-card border border-border bg-surface p-6">
          <div className="flex items-center gap-3">
            <StatusIndicator label={`Verification: ${statusLabel}`} tone={statusLabel === "verified" ? "success" : "warning"} />
          </div>
          {comment ? <p className="text-xs text-muted">Reviewer note: {comment}</p> : null}
          {error ? <p role="alert" className="text-sm text-danger">{error}</p> : null}
          {msg ? <p role="status" className="text-sm text-success">{msg}</p> : null}
          <FormField id="o-name" label="Legal name" required><Input id="o-name" required value={legalName} onChange={(e) => setLegalName(e.target.value)} /></FormField>
          <FormField id="o-email" label="Business email" required><Input id="o-email" type="email" required value={businessEmail} onChange={(e) => setBusinessEmail(e.target.value)} /></FormField>
          <FormField id="o-contact" label="Contact person" required><Input id="o-contact" required value={contactPerson} onChange={(e) => setContactPerson(e.target.value)} /></FormField>
          <FormField id="o-web" label="Website"><Input id="o-web" type="url" value={website} onChange={(e) => setWebsite(e.target.value)} /></FormField>
          <FormField id="o-desc" label="Description"><Textarea id="o-desc" value={description} onChange={(e) => setDescription(e.target.value)} /></FormField>
          <Button type="submit">Save organization</Button>
        </form>
      )}
    </WorkspaceShell>
  );
}
