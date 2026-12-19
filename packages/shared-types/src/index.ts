export const USER_ROLES = ["creator", "agency", "admin"] as const;
export type UserRole = (typeof USER_ROLES)[number];

export const USER_STATUSES = ["active", "disabled", "pending_deletion"] as const;
export type UserStatus = (typeof USER_STATUSES)[number];

export const AGENCY_MEMBER_ROLES = ["owner", "member"] as const;
export type AgencyMemberRole = (typeof AGENCY_MEMBER_ROLES)[number];

export const AGENCY_VERIFICATION_STATUSES = [
  "pending",
  "verified",
  "rejected",
  "suspended",
] as const;
export type AgencyVerificationStatus = (typeof AGENCY_VERIFICATION_STATUSES)[number];

export const SOCIAL_PLATFORMS = ["youtube", "instagram", "tiktok"] as const;
export type SocialPlatform = (typeof SOCIAL_PLATFORMS)[number];

export const CAMPAIGN_PLATFORMS = ["youtube", "instagram", "tiktok", "multi"] as const;
export type CampaignPlatform = (typeof CAMPAIGN_PLATFORMS)[number];

export const COMPENSATION_TYPES = [
  "fixed",
  "performance_based",
  "product_or_gifted",
  "unpaid",
] as const;
export type CompensationType = (typeof COMPENSATION_TYPES)[number];

export const CAMPAIGN_STATUSES = [
  "draft",
  "published",
  "paused",
  "active",
  "completed",
  "archived",
] as const;
export type CampaignStatus = (typeof CAMPAIGN_STATUSES)[number];

export const APPLICATION_STATUSES = [
  "pending",
  "accepted",
  "rejected",
  "withdrawn",
] as const;
export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];

export const SUBMISSION_STATUSES = [
  "submitted",
  "under_review",
  "changes_requested",
  "approved",
  "rejected",
] as const;
export type SubmissionStatus = (typeof SUBMISSION_STATUSES)[number];

export const CAMPAIGN_MEMBER_STATUSES = ["active", "removed", "completed"] as const;
export type CampaignMemberStatus = (typeof CAMPAIGN_MEMBER_STATUSES)[number];

export const METRIC_VERIFICATION_STATUSES = [
  "api_verified",
  "creator_reported",
  "admin_verified",
  "unavailable",
  "stale",
  "demo_only",
] as const;
export type MetricVerificationStatus = (typeof METRIC_VERIFICATION_STATUSES)[number];

export const SOCIAL_AUTH_STATUSES = [
  "connected",
  "revoked",
  "expired",
  "pending_approval",
  "unavailable",
] as const;
export type SocialAuthStatus = (typeof SOCIAL_AUTH_STATUSES)[number];

export const NOTIFICATION_CHANNELS = ["in_app", "email"] as const;
export type NotificationChannel = (typeof NOTIFICATION_CHANNELS)[number];

export const DELIVERY_STATUSES = ["pending", "sent", "failed", "read"] as const;
export type DeliveryStatus = (typeof DELIVERY_STATUSES)[number];

export const OUTBOX_STATUSES = ["pending", "delivered", "failed"] as const;
export type OutboxStatus = (typeof OUTBOX_STATUSES)[number];

export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown> | null;
    request_id?: string | null;
  };
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  dependencies?: Record<
    string,
    {
      status: "ok" | "unavailable" | "unconfigured";
      detail?: string | null;
    }
  >;
}

export interface PublicCampaignSummary {
  id: string;
  organization_id: string;
  organization_name: string;
  title: string;
  slug: string;
  platform: CampaignPlatform;
  category: string;
  content_type: string;
  compensation_type: CompensationType;
  compensation_amount: string | null;
  currency: string | null;
  max_creator_slots: number;
  application_deadline: string;
  submission_deadline: string;
  status: CampaignStatus;
  published_at: string | null;
}

export interface MetricObservation {
  platform: SocialPlatform;
  platform_video_id: string | null;
  metric_name: string;
  metric_value: number | null;
  captured_at: string;
  provider: string;
  verification_status: MetricVerificationStatus;
  authorization_source: string;
  metric_definition_version: string;
}
