import Link from "next/link";
import { CampaignCard } from "@/components/ui/CampaignCard";
import { EmptyState, ErrorState } from "@/components/ui/DataStates";
import { fetchPublicCampaigns, type CampaignFilterParams } from "@/lib/campaigns-server";

export default async function CampaignsPage({
  searchParams,
}: {
  searchParams: Promise<CampaignFilterParams>;
}) {
  const params = await searchParams;
  const result = await fetchPublicCampaigns(params);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-xl font-semibold text-ink">Campaigns</h1>
        <p className="mt-1 text-sm text-muted">
          Public listing of campaigns published by verified agencies. SLASH does not process payments in version 1.
        </p>
      </header>

      <search>
        <form
          action="/campaigns"
          method="GET"
          className="grid gap-3 rounded-card border border-border bg-surface p-4 md:grid-cols-5"
        >
          <div className="flex flex-col gap-1 md:col-span-2">
            <label htmlFor="filter-q" className="text-xs font-medium text-muted">
              Search
            </label>
            <input
              id="filter-q"
              name="q"
              type="search"
              defaultValue={params.q ?? ""}
              placeholder="Title, description, or category"
              className="min-h-[40px] rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm text-ink"
            />
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="filter-platform" className="text-xs font-medium text-muted">
              Platform
            </label>
            <select
              id="filter-platform"
              name="platform"
              defaultValue={params.platform ?? ""}
              className="min-h-[40px] rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm text-ink"
            >
              <option value="">All platforms</option>
              <option value="youtube">YouTube</option>
              <option value="instagram">Instagram</option>
              <option value="tiktok">TikTok</option>
              <option value="multi">Multi-platform</option>
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <label htmlFor="filter-comp" className="text-xs font-medium text-muted">
              Compensation
            </label>
            <select
              id="filter-comp"
              name="compensation_type"
              defaultValue={params.compensation_type ?? ""}
              className="min-h-[40px] rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm text-ink"
            >
              <option value="">All types</option>
              <option value="fixed">Fixed</option>
              <option value="performance_based">Performance-based</option>
              <option value="product_or_gifted">Product or gifted</option>
              <option value="unpaid">Unpaid</option>
            </select>
          </div>

          <div className="flex items-end gap-2">
            <div className="flex flex-1 flex-col gap-1">
              <label htmlFor="filter-sort" className="text-xs font-medium text-muted">
                Sort
              </label>
              <select
                id="filter-sort"
                name="sort"
                defaultValue={params.sort ?? "newest"}
                className="min-h-[40px] rounded-control border border-border-strong bg-surface px-2 py-1.5 text-sm text-ink"
              >
                <option value="newest">Newest</option>
                <option value="deadline_asc">Deadline soonest</option>
                <option value="deadline_desc">Deadline latest</option>
                <option value="compensation_desc">Highest amount</option>
              </select>
            </div>
            <button
              type="submit"
              className="inline-flex min-h-[40px] items-center justify-center rounded-control border border-accent bg-accent px-4 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
            >
              Filter
            </button>
          </div>
        </form>
      </search>

      {!result.ok ? (
        <ErrorState
          title="Campaign service unavailable"
          description="Unable to load campaigns from the API. Verify that the backend service is running."
        />
      ) : !result.data || result.data.items.length === 0 ? (
        <EmptyState
          title="No published campaigns match these filters"
          description="Verified agencies have not published matching campaigns yet. No placeholder records are displayed."
        />
      ) : (
        <div className="space-y-4">
          <p className="text-xs text-muted">{result.data.total} campaign(s) found</p>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {result.data.items.map((campaign) => (
              <CampaignCard key={campaign.id} campaign={campaign} />
            ))}
          </div>
          {result.data.total_pages > 1 ? (
            <nav aria-label="Campaign pages" className="flex items-center justify-between pt-2 text-sm">
              <span className="text-xs text-muted">
                Page {result.data.page} of {result.data.total_pages}
              </span>
              <div className="flex gap-2">
                {result.data.page > 1 ? (
                  <Link
                    href={`/campaigns?page=${result.data.page - 1}`}
                    className="rounded-control border border-border-strong bg-surface px-3 py-1.5 hover:bg-canvas"
                  >
                    Previous
                  </Link>
                ) : null}
                {result.data.page < result.data.total_pages ? (
                  <Link
                    href={`/campaigns?page=${result.data.page + 1}`}
                    className="rounded-control border border-border-strong bg-surface px-3 py-1.5 hover:bg-canvas"
                  >
                    Next
                  </Link>
                ) : null}
              </div>
            </nav>
          ) : null}
        </div>
      )}
    </div>
  );
}
