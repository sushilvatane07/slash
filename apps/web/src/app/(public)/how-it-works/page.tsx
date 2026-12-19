export default function HowItWorksPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold text-ink">How it works</h1>
      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-card border border-border bg-surface p-6">
          <h2 className="text-base font-semibold text-ink">For agencies</h2>
          <ol className="mt-3 list-inside list-decimal space-y-2 text-sm text-muted">
            <li>Register an account and complete organization verification details.</li>
            <li>Complete organization verification review.</li>
            <li>Create and publish campaign briefs and eligibility criteria.</li>
            <li>Review creator applications and accept participants.</li>
            <li>Review submitted video URLs, request revisions, or approve deliverables.</li>
          </ol>
        </section>
        <section className="rounded-card border border-border bg-surface p-6">
          <h2 className="text-base font-semibold text-ink">For creators</h2>
          <ol className="mt-3 list-inside list-decimal space-y-2 text-sm text-muted">
            <li>Register an account (18+ required) and complete creator profile details.</li>
            <li>Browse published campaigns and submit applications.</li>
            <li>Participate in accepted campaigns and publish content externally.</li>
            <li>Submit published video URLs and resubmit when revisions are requested.</li>
            <li>Review submission status and available authorized performance data.</li>
          </ol>
        </section>
      </div>
    </div>
  );
}
