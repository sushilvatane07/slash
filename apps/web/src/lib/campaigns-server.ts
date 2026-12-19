import type { PaginatedResponse, PublicCampaignSummary } from "@slash/shared-types";
import { API_BASE_URL } from "./api-client";

export interface PublicCampaignDetail extends PublicCampaignSummary {
  description: string;
  objective: string;
  client_name: string | null;
  target_audience: string;
  required_deliverables: string;
  creator_eligibility: string;
  required_hashtags: string[];
  required_mentions: string[];
  content_guidelines: string;
  compensation_details: string | null;
  applications_open_at: string;
  campaign_start_at: string;
  campaign_end_at: string;
  payments_processed_by_slash: boolean;
}

export interface CampaignFilterParams {
  q?: string;
  platform?: string;
  category?: string;
  compensation_type?: string;
  sort?: string;
  page?: string;
}

export async function fetchPublicCampaigns(
  params: CampaignFilterParams,
): Promise<{ ok: boolean; data?: PaginatedResponse<PublicCampaignSummary> }> {
  const qs = new URLSearchParams();
  if (params.q) qs.set("q", params.q);
  if (params.platform) qs.set("platform", params.platform);
  if (params.category) qs.set("category", params.category);
  if (params.compensation_type) qs.set("compensation_type", params.compensation_type);
  if (params.sort) qs.set("sort", params.sort);
  if (params.page) qs.set("page", params.page);

  try {
    const res = await fetch(`${API_BASE_URL}/campaigns?${qs.toString()}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) return { ok: false };
    return { ok: true, data: (await res.json()) as PaginatedResponse<PublicCampaignSummary> };
  } catch {
    return { ok: false };
  }
}

export async function fetchPublicCampaignBySlug(
  slug: string,
): Promise<PublicCampaignDetail | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/campaigns/${encodeURIComponent(slug)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!res.ok) return null;
    return (await res.json()) as PublicCampaignDetail;
  } catch {
    return null;
  }
}
