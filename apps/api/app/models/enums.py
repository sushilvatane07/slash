from enum import StrEnum


class UserRole(StrEnum):
    CREATOR = "creator"
    AGENCY = "agency"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    PENDING_DELETION = "pending_deletion"


class AgencyMemberRole(StrEnum):
    OWNER = "owner"
    MEMBER = "member"


class AgencyVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class SocialPlatform(StrEnum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"


class CampaignPlatform(StrEnum):
    YOUTUBE = "youtube"
    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"
    MULTI = "multi"


class CompensationType(StrEnum):
    FIXED = "fixed"
    PERFORMANCE_BASED = "performance_based"
    PRODUCT_OR_GIFTED = "product_or_gifted"
    UNPAID = "unpaid"


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    PAUSED = "paused"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ApplicationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class CampaignMemberStatus(StrEnum):
    ACTIVE = "active"
    REMOVED = "removed"
    COMPLETED = "completed"


class SubmissionStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    CHANGES_REQUESTED = "changes_requested"
    APPROVED = "approved"
    REJECTED = "rejected"


class SocialAuthStatus(StrEnum):
    CONNECTED = "connected"
    REVOKED = "revoked"
    EXPIRED = "expired"
    PENDING_APPROVAL = "pending_approval"
    UNAVAILABLE = "unavailable"


class MetricVerificationStatus(StrEnum):
    API_VERIFIED = "api_verified"
    CREATOR_REPORTED = "creator_reported"
    ADMIN_VERIFIED = "admin_verified"
    UNAVAILABLE = "unavailable"
    STALE = "stale"
    DEMO_ONLY = "demo_only"


class NotificationChannel(StrEnum):
    IN_APP = "in_app"
    EMAIL = "email"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    READ = "read"


class OutboxStatus(StrEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


class AbuseReportStatus(StrEnum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class DataRequestType(StrEnum):
    ACCESS = "access"
    DELETION = "deletion"


class DataRequestStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REJECTED = "rejected"


class AnalyticsDataMode(StrEnum):
    PROD = "prod"
    DEMO = "demo"


class AuthenticityStatus(StrEnum):
    ELIGIBLE = "eligible"
    PENDING_VERIFICATION = "pending_verification"
    ON_HOLD = "on_hold"
