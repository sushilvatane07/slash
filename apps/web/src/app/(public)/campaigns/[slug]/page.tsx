import Link from "next/link";
import { notFound } from "next/navigation";
import { ApplyToCampaignForm } from "@/components/campaigns/ApplyToCampaignForm";
import { StatusIndicator } from "@/components/ui/StatusIndicator";
import { fetchPublicCampaignBySlug } from "@/lib/campaigns-server";
import { getServerSessionUser } from "@/lib/server-auth";

export default async function CampaignDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const campaign = await fetchPublicCampaignBySlug(slug);
  if (!campaign) {
    notFound();
  }
  const user = await getServerSessionUser();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link href="/campaigns" className="text-sm font-medium text-accent hover:underline">
          Back to campaigns
        </Link>
        <StatusIndicator label={campaign.status} tone="info" />
      </div>

      <article className="space-y-6 rounded-card border border-border bg-surface p-6 md:p-8">
        <header className="border-b border-border pb-4">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">
            {campaign.platform} / {campaign.category}
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">{campaign.title}</h1>
          <p className="mt-1 text-sm text-muted">Published by {campaign.organization_name}</p>
        </header>

        <section className="grid gap-6 md:grid-cols-3">
          <div className="space-y-4 md:col-span-2">
            <div>
              <h2 className="text-sm font-semibold text-ink">Description</h2>
              <p className="mt-1 whitespace-pre-line text-sm text-muted">{campaign.description}</p>
            </div>
            <div>
              <h2 className="text-sm font-semibold text-ink">Objective</h2>
              <p className="mt-1 text-sm text-muted">{campaign.objective}</p>
            </div>
            <div>
              <h2 className="text-sm font-semibold text-ink">Required deliverables</h2>
              <p className="mt-1 whitespace-pre-line text-sm text-muted">{campaign.required_deliverables}</p>
            </div>
            <div>
              <h2 className="text-sm font-semibold text-ink">Creator eligibility</h2>
              <p className="mt-1 whitespace-pre-line text-sm text-muted">{campaign.creator_eligibility}</p>
            </div>
            <div>
              <h2 className="text-sm font-semibold text-ink">Content guidelines</h2>
              <p className="mt-1 whitespace-pre-line text-sm text-muted">{campaign.content_guidelines}</p>
            </div>
            {campaign.required_hashtags.length > 0 || campaign.required_mentions.length > 0 ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <h2 className="text-sm font-semibold text-ink">Required hashtags</h2>
                  <p className="mt-1 text-sm text-muted">
                    {campaign.required_hashtags.join(", ") || "None specified"}
                  </p>
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-ink">Required mentions</h2>
                  <p className="mt-1 text-sm text-muted">
                    {campaign.required_mentions.join(", ") || "None specified"}
                  </p>
                </div>
              </div>
            ) : null}
          </div>

          <aside className="space-y-4 rounded-card border border-border bg-canvas p-4">
            <h2 className="text-sm font-semibold text-ink">Campaign terms</h2>
            <dl className="space-y-2 text-xs text-muted">
              <div className="flex justify-between gap-2">
                <dt>Compensation</dt>
                <dd className="font-medium text-ink">
                  {campaign.compensation_type}
                  {campaign.compensation_amount && campaign.currency
                    ? ` (${campaign.currency} ${campaign.compensation_amount})`
                    : ""}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt>Creator slots</dt>
                <dd className="font-medium text-ink tabular-nums">{campaign.max_creator_slots}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt>Application deadline</dt>
                <dd className="font-medium text-ink tabular-nums">
                  {campaign.application_deadline.slice(0, 10)}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt>Submission deadline</dt>
                <dd className="font-medium text-ink tabular-nums">
                  {campaign.submission_deadline.slice(0, 10)}
                </dd>
              </div>
            </dl>
            <p className="border-t border-border pt-3 text-xs text-muted">
              SLASH does not process payments or escrow in version 1.
            </p>
            {user?.role === "creator" ? (
              <ApplyToCampaignForm campaignId={campaign.id} />
            ) : user ? (
              <p className="text-xs text-muted">Only creator accounts can apply to campaigns.</p>
            ) : (
              <Link
                href="/login"
                className="inline-flex min-h-[44px] w-full items-center justify-center rounded-control border border-accent bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Sign in to apply
              </Link>
            )}
          </aside>
        </section>
      </article>
    </div>
  );
}
