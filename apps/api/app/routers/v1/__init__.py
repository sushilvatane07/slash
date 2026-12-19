from fastapi import APIRouter

from app.routers.v1 import (
    admin,
    admin_ops,
    agency_moderation,
    analytics,
    applications,
    auth,
    campaigns,
    creators,
    dashboards,
    health,
    metrics,
    notifications,
    oauth_google,
    organizations,
    social_accounts,
    submissions,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(oauth_google.router)
api_v1_router.include_router(creators.router)
api_v1_router.include_router(social_accounts.router)
api_v1_router.include_router(social_accounts.admin_social_router)
api_v1_router.include_router(organizations.router)
api_v1_router.include_router(campaigns.public_router)
api_v1_router.include_router(campaigns.agency_router)
api_v1_router.include_router(applications.creator_router)
api_v1_router.include_router(applications.agency_router)
api_v1_router.include_router(agency_moderation.router)
api_v1_router.include_router(submissions.creator_router)
api_v1_router.include_router(submissions.agency_router)
api_v1_router.include_router(submissions.sync_router)
api_v1_router.include_router(dashboards.router)
api_v1_router.include_router(analytics.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(metrics.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(admin_ops.router)
