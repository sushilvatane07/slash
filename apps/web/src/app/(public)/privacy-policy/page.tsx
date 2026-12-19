import { StatusIndicator } from "@/components/ui/StatusIndicator";

export default function PrivacyPolicyPage() {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold text-ink">Privacy Policy</h1>
        <StatusIndicator label="Unpublished draft: pending legal review" tone="warning" />
      </div>
      <div className="rounded-card border border-border bg-surface p-6 text-sm text-muted">
        <p>
          This page structure is reserved for the final Privacy Policy reviewed and approved by qualified legal counsel.
        </p>
        <p className="mt-2">
          Publication is blocked until legal entity details, registered contact information, jurisdiction, and data retention periods are supplied by the product owner.
        </p>
      </div>
    </div>
  );
}
