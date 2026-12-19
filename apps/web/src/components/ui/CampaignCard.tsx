import Link from "next/link";
import type { PublicCampaignSummary } from "@slash/shared-types";
import { StatusIndicator } from "./StatusIndicator";

function formatCompensation(campaign: PublicCampaignSummary): string {
  switch (campaign.compensation_type) {
    case "fixed":
      return campaign.compensation_amount && campaign.currency
        ? `Fixed: ${campaign.currency} ${campaign.compensation_amount}`
        : "Fixed compensation";
    case "performance_based":
      return "Performance-based";
    case "product_or_gifted":
      return "Product or gifted";
    case "unpaid":
      return "Unpaid";
  }
}

export function CampaignCard({ campaign }: { campaign: PublicCampaignSummary }) {
  return (
    <article className="flex flex-col justify-between rounded-card border border-border bg-surface p-4 shadow-card">
      <div>
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-muted">
            {campaign.platform}
          </span>
          <StatusIndicator label={campaign.status} tone="info" />
        </div>
        <h2 className="mt-2 text-base font-semibold text-ink">
          <Link href={`/campaigns/${campaign.slug}`} className="hover:text-accent hover:underline">
            {campaign.title}
          </Link>
        </h2>
        <p className="mt-1 text-sm text-muted">{campaign.organization_name}</p>
      </div>

      <dl className="mt-4 space-y-1 border-t border-border pt-3 text-xs text-muted">
        <div className="flex justify-between gap-2">
          <dt>Category</dt>
          <dd className="text-ink">{campaign.category}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt>Compensation</dt>
          <dd className="text-ink">{formatCompensation(campaign)}</dd>
        </div>
        <div className="flex justify-between gap-2">
          <dt>Application deadline</dt>
          <dd className="text-ink tabular-nums">
            {new Date(campaign.application_deadline).toISOString().slice(0, 10)}
          </dd>
        </div>
      </dl>
    </article>
  );
}
