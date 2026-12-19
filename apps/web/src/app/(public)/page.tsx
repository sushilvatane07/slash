import Link from "next/link";
import { ArrowRight, CheckCircle2, Layers, LineChart, ShieldCheck } from "lucide-react";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { fetchApiHealth } from "@/lib/api-client";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Agency verification",
    description:
      "Agencies register and submit organization details for verification before any campaign can be published.",
  },
  {
    step: "02",
    title: "Campaign publishing",
    description:
      "Verified agencies publish requirements, deliverables, deadlines, creator slots, and external compensation terms.",
  },
  {
    step: "03",
    title: "Applications and submissions",
    description:
      "Creators apply to campaigns across multiple agencies. Accepted creators submit published YouTube, Instagram Reels, or TikTok URLs.",
  },
  {
    step: "04",
    title: "Review and authorized metrics",
    description:
      "Agencies approve deliverables or request revisions while preserving version history. Metrics come only from approved API integrations.",
  },
];

const ROLE_CARDS = [
  {
    title: "Creators",
    points: [
      "Discover published campaigns from verified agencies.",
      "Apply to and participate in multiple campaigns across different agencies.",
      "Submit published video URLs and resubmit revised versions.",
      "Track submissions, revision requests, and available authorized metrics.",
    ],
  },
  {
    title: "Agencies",
    points: [
      "Manage organization profile and verification details.",
      "Create drafts and publish campaigns once verification is complete.",
      "Review applications, manage slots, and accept participants.",
      "Approve or request changes on submissions and review campaign analytics.",
    ],
  },
];

export default async function HomePage() {
  const health = await fetchApiHealth();
  const apiStatus = health?.status === "ok" ? "Online" : "Unavailable";
  const apiTone = health?.status === "ok" ? "success" : "warning";

  return (
    <div className="space-y-10">
      {/* Typography-led Hero */}
      <section
        aria-labelledby="hero-heading"
        className="rounded-card border border-border bg-surface p-6 md:p-10"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="text-xs font-semibold uppercase tracking-widest text-muted">
            SLASH
          </span>
          <StatusIndicator label={`API: ${apiStatus}`} tone={apiTone} />
        </div>

        <h1
          id="hero-heading"
          className="mt-4 max-w-3xl text-3xl font-semibold tracking-tight text-ink md:text-4xl"
        >
          Creator campaign management and social media intelligence
        </h1>

        <p className="mt-4 max-w-2xl text-base text-muted leading-relaxed">
          SLASH connects verified marketing agencies with content creators in a structured workflow: campaign briefs, creator applications, versioned video URL submissions, and authorized historical performance tracking.
        </p>

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/campaigns"
            className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-control border border-accent bg-accent px-5 py-2 text-sm font-medium text-white hover:bg-accent-hover"
          >
            Browse campaigns
            <ArrowRight className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          </Link>
          <Link
            href="/register"
            className="inline-flex min-h-[44px] items-center justify-center rounded-control border border-border-strong bg-surface px-5 py-2 text-sm font-medium text-ink hover:bg-canvas"
          >
            Create account
          </Link>
          <Link
            href="/how-it-works"
            className="inline-flex min-h-[44px] items-center justify-center rounded-control border border-transparent px-4 py-2 text-sm font-medium text-accent hover:bg-accent-subtle"
          >
            How it works
          </Link>
        </div>

        <dl className="mt-8 grid gap-4 border-t border-border pt-6 text-xs text-muted sm:grid-cols-3">
          <div>
            <dt className="font-semibold uppercase tracking-wide text-ink">Agency access</dt>
            <dd className="mt-1">Only verified agencies can publish campaigns.</dd>
          </div>
          <div>
            <dt className="font-semibold uppercase tracking-wide text-ink">Submission links</dt>
            <dd className="mt-1">YouTube, Instagram Reels, and TikTok published URLs.</dd>
          </div>
          <div>
            <dt className="font-semibold uppercase tracking-wide text-ink">Data policy</dt>
            <dd className="mt-1">No scraping. Missing API metrics remain null, never zero.</dd>
          </div>
        </dl>
      </section>

      {/* Two Connected Modules */}
      <section aria-labelledby="modules-heading" className="space-y-4">
        <h2 id="modules-heading" className="text-lg font-semibold text-ink">
          Platform modules
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-card border border-border bg-surface p-6">
            <div className="flex items-center gap-2 text-ink">
              <Layers className="h-5 w-5 text-accent" strokeWidth={1.75} aria-hidden="true" />
              <h3 className="text-base font-semibold">SLASH Campaigns</h3>
            </div>
            <p className="mt-2 text-sm text-muted">
              Operational campaign workflow connecting agencies and creators from discovery to deliverable approval.
            </p>
            <ul className="mt-4 space-y-2 text-sm text-muted">
              <li>Public discovery with search, platform, category, compensation, and deadline filters.</li>
              <li>Authenticated creator applications with duplicate prevention and slot limits.</li>
              <li>Immutable submission versions and review history for revisions and approvals.</li>
            </ul>
          </div>

          <div className="rounded-card border border-border bg-surface p-6">
            <div className="flex items-center gap-2 text-ink">
              <LineChart className="h-5 w-5 text-accent" strokeWidth={1.75} aria-hidden="true" />
              <h3 className="text-base font-semibold">SLASH Intelligence</h3>
            </div>
            <p className="mt-2 text-sm text-muted">
              Authorized social analytics backed by append-only historical metric snapshots.
            </p>
            <ul className="mt-4 space-y-2 text-sm text-muted">
              <li>Independent provider adapters starting with authorized YouTube API integration.</li>
              <li>Latest-snapshot aggregation so campaign totals never double-count historical rows.</li>
              <li>Live campaign operations isolated from downstream analytical processing.</li>
            </ul>
          </div>
        </div>
      </section>

      {/* Structured 4-step Workflow */}
      <section aria-labelledby="workflow-heading" className="space-y-4">
        <h2 id="workflow-heading" className="text-lg font-semibold text-ink">
          Workflow overview
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {WORKFLOW_STEPS.map((item) => (
            <div key={item.step} className="rounded-card border border-border bg-surface p-5">
              <span className="font-mono text-xs font-semibold text-accent">{item.step}</span>
              <h3 className="mt-2 text-sm font-semibold text-ink">{item.title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-muted">{item.description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Roles */}
      <section aria-labelledby="roles-heading" className="space-y-4">
        <h2 id="roles-heading" className="text-lg font-semibold text-ink">
          Account roles and isolation
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          {ROLE_CARDS.map((card) => (
            <div key={card.title} className="rounded-card border border-border bg-surface p-5">
              <h3 className="text-sm font-semibold text-ink">{card.title}</h3>
              <ul className="mt-3 space-y-2 text-xs text-muted">
                {card.points.map((pt) => (
                  <li key={pt} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" strokeWidth={1.75} aria-hidden="true" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* Live Integration Status */}
      <section aria-labelledby="integrations-heading" className="rounded-card border border-border bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="integrations-heading" className="text-base font-semibold text-ink">
            Integration status
          </h2>
          <span className="text-xs text-muted">Live provider availability</span>
        </div>
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {[
            { key: "youtube_integration", label: "YouTube API" },
            { key: "tiktok_integration", label: "TikTok Display API" },
            { key: "instagram_integration", label: "Instagram Insights API" },
          ].map((item) => {
            const dep = health?.dependencies?.[item.key];
            const configured = dep?.status === "ok";
            return (
              <div
                key={item.key}
                className="flex flex-col gap-2 rounded-control border border-border bg-canvas p-3"
              >
                <span className="text-xs font-medium text-ink">{item.label}</span>
                <StatusIndicator
                  label={
                    dep
                      ? configured
                        ? "Configured"
                        : "Pending credentials"
                      : "API offline"
                  }
                  tone={configured ? "success" : "neutral"}
                />
              </div>
            );
          })}
        </div>
      </section>

      {/* Version 1 Scope & Transparency */}
      <section
        aria-labelledby="scope-heading"
        className="rounded-card border border-border bg-surface p-6"
      >
        <div className="flex items-center gap-2 text-ink">
          <ShieldCheck className="h-5 w-5 text-accent" strokeWidth={1.75} aria-hidden="true" />
          <h2 id="scope-heading" className="text-base font-semibold">
            Version 1 scope and disclosures
          </h2>
        </div>
        <ul className="mt-3 grid gap-2 text-xs text-muted sm:grid-cols-2">
          <li>Registration is restricted to adults aged 18 or older, subject to legal review.</li>
          <li>Payments, escrow, direct messaging, and mobile apps are outside version 1.</li>
          <li>Compensation terms are informational and settled outside SLASH in version 1.</li>
          <li>No automated metrics are promised until approved API permissions are connected.</li>
        </ul>
      </section>
    </div>
  );
}
