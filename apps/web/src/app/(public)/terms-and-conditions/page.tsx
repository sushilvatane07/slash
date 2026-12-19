import { StatusIndicator } from "@/components/ui/StatusIndicator";

export default function TermsAndConditionsPage() {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-semibold text-ink">Terms and Conditions</h1>
        <StatusIndicator label="Unpublished draft: pending legal review" tone="warning" />
      </div>
      <div className="rounded-card border border-border bg-surface p-6 text-sm text-muted">
        <p>
          This page structure is reserved for the final Terms and Conditions reviewed and approved by qualified legal counsel.
        </p>
        <p className="mt-2">
          Publication is blocked until legal entity details, jurisdiction, age eligibility terms, and platform rules are supplied and approved.
        </p>
      </div>
    </div>
  );
}
