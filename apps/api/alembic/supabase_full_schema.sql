BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 897e6e30df3b

CREATE TABLE growth_index_snapshots (
    entity_type VARCHAR(24) NOT NULL, 
    entity_id UUID NOT NULL, 
    score NUMERIC(8, 4), 
    algorithm_version VARCHAR(32) NOT NULL, 
    period_start TIMESTAMP WITH TIME ZONE NOT NULL, 
    period_end TIMESTAMP WITH TIME ZONE NOT NULL, 
    input_metrics JSONB NOT NULL, 
    data_source VARCHAR(120) NOT NULL, 
    completeness_ratio NUMERIC(5, 4), 
    calculated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_growth_index_snapshots PRIMARY KEY (id), 
    CONSTRAINT ck_growth_index_snapshots_entity_type_valid CHECK (entity_type IN ('video', 'campaign', 'creator')), 
    CONSTRAINT ck_growth_index_snapshots_completeness_ratio_range CHECK (completeness_ratio IS NULL OR (completeness_ratio >= 0 AND completeness_ratio <= 1))
);

CREATE INDEX ix_growth_index_entity ON growth_index_snapshots (entity_type, entity_id, calculated_at);

CREATE TABLE outbox_events (
    event_id UUID NOT NULL, 
    aggregate_type VARCHAR(80) NOT NULL, 
    aggregate_id UUID NOT NULL, 
    event_type VARCHAR(120) NOT NULL, 
    schema_version VARCHAR(24) NOT NULL, 
    payload JSONB NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    attempts INTEGER NOT NULL, 
    next_retry_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    last_error TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    delivered_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    CONSTRAINT pk_outbox_events PRIMARY KEY (id), 
    CONSTRAINT ck_outbox_events_status_valid CHECK (status IN ('pending', 'delivered', 'failed')), 
    CONSTRAINT uq_outbox_events_event_id UNIQUE (event_id)
);

CREATE INDEX ix_outbox_events_aggregate_id ON outbox_events (aggregate_id);

CREATE INDEX ix_outbox_events_aggregate_type ON outbox_events (aggregate_type);

CREATE INDEX ix_outbox_events_event_type ON outbox_events (event_type);

CREATE INDEX ix_outbox_status_next_retry ON outbox_events (status, next_retry_at);

CREATE TABLE users (
    email VARCHAR(320) NOT NULL, 
    password_hash VARCHAR(255), 
    role VARCHAR(24) NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    email_verified_at TIMESTAMP WITH TIME ZONE, 
    confirmed_adult_18_plus BOOLEAN NOT NULL, 
    confirmed_adult_at TIMESTAMP WITH TIME ZONE, 
    policy_acknowledged_at TIMESTAMP WITH TIME ZONE, 
    policy_version VARCHAR(64), 
    mfa_enabled BOOLEAN NOT NULL, 
    last_login_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_users PRIMARY KEY (id), 
    CONSTRAINT ck_users_role_valid CHECK (role IN ('creator', 'agency', 'admin')), 
    CONSTRAINT ck_users_status_valid CHECK (status IN ('active', 'disabled', 'pending_deletion'))
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_role ON users (role);

CREATE INDEX ix_users_status ON users (status);

CREATE TABLE abuse_reports (
    reporter_user_id UUID, 
    target_type VARCHAR(48) NOT NULL, 
    target_id VARCHAR(120) NOT NULL, 
    reason TEXT NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    resolution_note TEXT, 
    resolved_by UUID, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    resolved_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    CONSTRAINT pk_abuse_reports PRIMARY KEY (id), 
    CONSTRAINT ck_abuse_reports_status_valid CHECK (status IN ('open', 'under_review', 'resolved', 'dismissed')), 
    CONSTRAINT fk_abuse_reports_reporter_user_id_users FOREIGN KEY(reporter_user_id) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT fk_abuse_reports_resolved_by_users FOREIGN KEY(resolved_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_abuse_reports_status ON abuse_reports (status);

CREATE TABLE audit_logs (
    actor_user_id UUID, 
    actor_role VARCHAR(24), 
    action VARCHAR(120) NOT NULL, 
    resource_type VARCHAR(80) NOT NULL, 
    resource_id VARCHAR(120) NOT NULL, 
    organization_id UUID, 
    metadata JSONB NOT NULL, 
    ip_address VARCHAR(64), 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_audit_logs PRIMARY KEY (id), 
    CONSTRAINT fk_audit_logs_actor_user_id_users FOREIGN KEY(actor_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_actor_user_id ON audit_logs (actor_user_id);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_org_created ON audit_logs (organization_id, created_at);

CREATE INDEX ix_audit_logs_organization_id ON audit_logs (organization_id);

CREATE INDEX ix_audit_logs_resource ON audit_logs (resource_type, resource_id);

CREATE TABLE creator_profiles (
    user_id UUID NOT NULL, 
    display_name VARCHAR(120) NOT NULL, 
    bio TEXT, 
    country_code VARCHAR(2), 
    niches VARCHAR[] NOT NULL, 
    onboarding_completed_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_creator_profiles PRIMARY KEY (id), 
    CONSTRAINT fk_creator_profiles_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_creator_profiles_user_id ON creator_profiles (user_id);

CREATE TABLE data_requests (
    user_id UUID NOT NULL, 
    request_type VARCHAR(24) NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    handled_by UUID, 
    notes TEXT, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    completed_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    CONSTRAINT pk_data_requests PRIMARY KEY (id), 
    CONSTRAINT ck_data_requests_request_type_valid CHECK (request_type IN ('access', 'deletion')), 
    CONSTRAINT ck_data_requests_status_valid CHECK (status IN ('pending', 'in_progress', 'completed', 'rejected')), 
    CONSTRAINT fk_data_requests_handled_by_users FOREIGN KEY(handled_by) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT fk_data_requests_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_data_requests_status ON data_requests (status);

CREATE INDEX ix_data_requests_user_id ON data_requests (user_id);

CREATE TABLE notifications (
    recipient_user_id UUID NOT NULL, 
    event_type VARCHAR(80) NOT NULL, 
    deduplication_key VARCHAR(255) NOT NULL, 
    channel VARCHAR(16) NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    body TEXT NOT NULL, 
    payload JSONB NOT NULL, 
    delivery_status VARCHAR(24) NOT NULL, 
    attempts INTEGER NOT NULL, 
    last_error TEXT, 
    sent_at TIMESTAMP WITH TIME ZONE, 
    read_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_notifications PRIMARY KEY (id), 
    CONSTRAINT ck_notifications_channel_valid CHECK (channel IN ('in_app', 'email')), 
    CONSTRAINT ck_notifications_delivery_status_valid CHECK (delivery_status IN ('pending', 'sent', 'failed', 'read')), 
    CONSTRAINT fk_notifications_recipient_user_id_users FOREIGN KEY(recipient_user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_notifications_deduplication_key UNIQUE (deduplication_key)
);

CREATE INDEX ix_notifications_delivery_status ON notifications (delivery_status);

CREATE INDEX ix_notifications_event_type ON notifications (event_type);

CREATE INDEX ix_notifications_recipient_created ON notifications (recipient_user_id, created_at);

CREATE INDEX ix_notifications_recipient_user_id ON notifications (recipient_user_id);

CREATE TABLE organizations (
    legal_name VARCHAR(200) NOT NULL, 
    slug VARCHAR(120) NOT NULL, 
    website VARCHAR(500), 
    business_email VARCHAR(320) NOT NULL, 
    contact_person VARCHAR(200) NOT NULL, 
    description TEXT, 
    business_details JSONB NOT NULL, 
    verification_status VARCHAR(32) NOT NULL, 
    verified_by UUID, 
    verified_at TIMESTAMP WITH TIME ZONE, 
    verification_comment TEXT, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_organizations PRIMARY KEY (id), 
    CONSTRAINT ck_organizations_verification_status_valid CHECK (verification_status IN ('pending', 'verified', 'rejected', 'suspended')), 
    CONSTRAINT fk_organizations_verified_by_users FOREIGN KEY(verified_by) REFERENCES users (id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX ix_organizations_slug ON organizations (slug);

CREATE INDEX ix_organizations_verification_status ON organizations (verification_status);

CREATE TABLE social_accounts (
    creator_user_id UUID NOT NULL, 
    platform VARCHAR(24) NOT NULL, 
    platform_account_id VARCHAR(160) NOT NULL, 
    handle VARCHAR(160), 
    channel_url VARCHAR(500), 
    authorization_status VARCHAR(32) NOT NULL, 
    scopes VARCHAR[] NOT NULL, 
    connected_at TIMESTAMP WITH TIME ZONE, 
    last_refreshed_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_social_accounts PRIMARY KEY (id), 
    CONSTRAINT ck_social_accounts_auth_status_valid CHECK (authorization_status IN ('connected', 'revoked', 'expired', 'pending_approval', 'unavailable')), 
    CONSTRAINT ck_social_accounts_platform_valid CHECK (platform IN ('youtube', 'instagram', 'tiktok')), 
    CONSTRAINT fk_social_accounts_creator_user_id_users FOREIGN KEY(creator_user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT platform_account UNIQUE (platform, platform_account_id)
);

CREATE INDEX ix_social_accounts_creator_user_id ON social_accounts (creator_user_id);

CREATE INDEX ix_social_accounts_platform ON social_accounts (platform);

CREATE TABLE api_connections (
    social_account_id UUID, 
    provider VARCHAR(24) NOT NULL, 
    encrypted_access_token TEXT, 
    encrypted_refresh_token TEXT, 
    key_version VARCHAR(16) NOT NULL, 
    token_expires_at TIMESTAMP WITH TIME ZONE, 
    status VARCHAR(32) NOT NULL, 
    last_error TEXT, 
    last_success_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_api_connections PRIMARY KEY (id), 
    CONSTRAINT ck_api_connections_provider_valid CHECK (provider IN ('youtube', 'instagram', 'tiktok')), 
    CONSTRAINT fk_api_connections_social_account_id_social_accounts FOREIGN KEY(social_account_id) REFERENCES social_accounts (id) ON DELETE CASCADE
);

CREATE INDEX ix_api_connections_provider ON api_connections (provider);

CREATE INDEX ix_api_connections_social_account_id ON api_connections (social_account_id);

CREATE TABLE campaigns (
    organization_id UUID NOT NULL, 
    title VARCHAR(200) NOT NULL, 
    slug VARCHAR(180) NOT NULL, 
    description TEXT NOT NULL, 
    objective VARCHAR(300) NOT NULL, 
    client_name VARCHAR(200), 
    platform VARCHAR(24) NOT NULL, 
    content_type VARCHAR(100) NOT NULL, 
    target_audience TEXT NOT NULL, 
    category VARCHAR(100) NOT NULL, 
    required_deliverables TEXT NOT NULL, 
    creator_eligibility TEXT NOT NULL, 
    required_hashtags VARCHAR[] NOT NULL, 
    required_mentions VARCHAR[] NOT NULL, 
    content_guidelines TEXT NOT NULL, 
    compensation_type VARCHAR(32) NOT NULL, 
    compensation_amount NUMERIC(14, 2), 
    currency VARCHAR(3), 
    compensation_details TEXT, 
    max_creator_slots INTEGER NOT NULL, 
    applications_open_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    application_deadline TIMESTAMP WITH TIME ZONE NOT NULL, 
    campaign_start_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    campaign_end_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    submission_deadline TIMESTAMP WITH TIME ZONE NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    created_by UUID NOT NULL, 
    published_at TIMESTAMP WITH TIME ZONE, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_campaigns PRIMARY KEY (id), 
    CONSTRAINT ck_campaigns_compensation_type_valid CHECK (compensation_type IN ('fixed', 'performance_based', 'product_or_gifted', 'unpaid')), 
    CONSTRAINT ck_campaigns_platform_valid CHECK (platform IN ('youtube', 'instagram', 'tiktok', 'multi')), 
    CONSTRAINT ck_campaigns_status_valid CHECK (status IN ('draft', 'published', 'paused', 'active', 'completed', 'archived')), 
    CONSTRAINT ck_campaigns_application_window_valid CHECK (application_deadline >= applications_open_at), 
    CONSTRAINT ck_campaigns_campaign_window_valid CHECK (campaign_end_at >= campaign_start_at), 
    CONSTRAINT ck_campaigns_compensation_amount_non_negative CHECK (compensation_amount IS NULL OR compensation_amount >= 0), 
    CONSTRAINT ck_campaigns_max_creator_slots_positive CHECK (max_creator_slots > 0), 
    CONSTRAINT ck_campaigns_submission_after_start CHECK (submission_deadline >= campaign_start_at), 
    CONSTRAINT fk_campaigns_created_by_users FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_campaigns_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE RESTRICT
);

CREATE INDEX ix_campaigns_application_deadline ON campaigns (application_deadline);

CREATE INDEX ix_campaigns_category ON campaigns (category);

CREATE INDEX ix_campaigns_compensation_type ON campaigns (compensation_type);

CREATE INDEX ix_campaigns_organization_id ON campaigns (organization_id);

CREATE INDEX ix_campaigns_platform ON campaigns (platform);

CREATE UNIQUE INDEX ix_campaigns_slug ON campaigns (slug);

CREATE INDEX ix_campaigns_status ON campaigns (status);

CREATE INDEX ix_campaigns_status_platform_deadline ON campaigns (status, platform, application_deadline);

CREATE TABLE organization_memberships (
    organization_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    member_role VARCHAR(24) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_organization_memberships PRIMARY KEY (id), 
    CONSTRAINT ck_organization_memberships_member_role_valid CHECK (member_role IN ('owner', 'member')), 
    CONSTRAINT fk_organization_memberships_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE, 
    CONSTRAINT fk_organization_memberships_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT org_user UNIQUE (organization_id, user_id)
);

CREATE INDEX ix_org_memberships_user_org ON organization_memberships (user_id, organization_id);

CREATE INDEX ix_organization_memberships_organization_id ON organization_memberships (organization_id);

CREATE INDEX ix_organization_memberships_user_id ON organization_memberships (user_id);

CREATE TABLE campaign_applications (
    campaign_id UUID NOT NULL, 
    organization_id UUID NOT NULL, 
    creator_user_id UUID NOT NULL, 
    message TEXT NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    applied_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    reviewed_at TIMESTAMP WITH TIME ZONE, 
    reviewed_by UUID, 
    decision_comment TEXT, 
    id UUID NOT NULL, 
    CONSTRAINT pk_campaign_applications PRIMARY KEY (id), 
    CONSTRAINT ck_campaign_applications_status_valid CHECK (status IN ('pending', 'accepted', 'rejected', 'withdrawn')), 
    CONSTRAINT fk_campaign_applications_campaign_id_campaigns FOREIGN KEY(campaign_id) REFERENCES campaigns (id) ON DELETE CASCADE, 
    CONSTRAINT fk_campaign_applications_creator_user_id_users FOREIGN KEY(creator_user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT fk_campaign_applications_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_campaign_applications_reviewed_by_users FOREIGN KEY(reviewed_by) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT campaign_creator UNIQUE (campaign_id, creator_user_id)
);

CREATE INDEX ix_applications_campaign_status ON campaign_applications (campaign_id, status);

CREATE INDEX ix_campaign_applications_campaign_id ON campaign_applications (campaign_id);

CREATE INDEX ix_campaign_applications_creator_user_id ON campaign_applications (creator_user_id);

CREATE INDEX ix_campaign_applications_organization_id ON campaign_applications (organization_id);

CREATE INDEX ix_campaign_applications_status ON campaign_applications (status);

CREATE TABLE campaign_members (
    campaign_id UUID NOT NULL, 
    organization_id UUID NOT NULL, 
    creator_user_id UUID NOT NULL, 
    application_id UUID NOT NULL, 
    status VARCHAR(24) NOT NULL, 
    joined_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_campaign_members PRIMARY KEY (id), 
    CONSTRAINT ck_campaign_members_status_valid CHECK (status IN ('active', 'removed', 'completed')), 
    CONSTRAINT fk_campaign_members_application_id_campaign_applications FOREIGN KEY(application_id) REFERENCES campaign_applications (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_campaign_members_campaign_id_campaigns FOREIGN KEY(campaign_id) REFERENCES campaigns (id) ON DELETE CASCADE, 
    CONSTRAINT fk_campaign_members_creator_user_id_users FOREIGN KEY(creator_user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT fk_campaign_members_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_campaign_members_application_id UNIQUE (application_id), 
    CONSTRAINT member_campaign_creator UNIQUE (campaign_id, creator_user_id)
);

CREATE INDEX ix_campaign_members_campaign_id ON campaign_members (campaign_id);

CREATE INDEX ix_campaign_members_creator_user_id ON campaign_members (creator_user_id);

CREATE INDEX ix_campaign_members_organization_id ON campaign_members (organization_id);

CREATE INDEX ix_campaign_members_status ON campaign_members (status);

CREATE TABLE video_submissions (
    campaign_member_id UUID NOT NULL, 
    campaign_id UUID NOT NULL, 
    organization_id UUID NOT NULL, 
    creator_user_id UUID NOT NULL, 
    platform VARCHAR(24) NOT NULL, 
    current_version_number INTEGER NOT NULL, 
    status VARCHAR(32) NOT NULL, 
    submitted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    CONSTRAINT pk_video_submissions PRIMARY KEY (id), 
    CONSTRAINT ck_video_submissions_platform_valid CHECK (platform IN ('youtube', 'instagram', 'tiktok')), 
    CONSTRAINT ck_video_submissions_status_valid CHECK (status IN ('submitted', 'under_review', 'changes_requested', 'approved', 'rejected')), 
    CONSTRAINT ck_video_submissions_version_number_positive CHECK (current_version_number >= 1), 
    CONSTRAINT fk_video_submissions_campaign_id_campaigns FOREIGN KEY(campaign_id) REFERENCES campaigns (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_video_submissions_campaign_member_id_campaign_members FOREIGN KEY(campaign_member_id) REFERENCES campaign_members (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_video_submissions_creator_user_id_users FOREIGN KEY(creator_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_video_submissions_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE RESTRICT
);

CREATE INDEX ix_submissions_org_status ON video_submissions (organization_id, status);

CREATE INDEX ix_video_submissions_campaign_id ON video_submissions (campaign_id);

CREATE INDEX ix_video_submissions_campaign_member_id ON video_submissions (campaign_member_id);

CREATE INDEX ix_video_submissions_creator_user_id ON video_submissions (creator_user_id);

CREATE INDEX ix_video_submissions_organization_id ON video_submissions (organization_id);

CREATE INDEX ix_video_submissions_platform ON video_submissions (platform);

CREATE INDEX ix_video_submissions_status ON video_submissions (status);

CREATE TABLE submission_versions (
    submission_id UUID NOT NULL, 
    version_number INTEGER NOT NULL, 
    original_url VARCHAR(1000) NOT NULL, 
    normalized_url VARCHAR(1000) NOT NULL, 
    platform_video_id VARCHAR(160), 
    notes TEXT, 
    created_by UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_submission_versions PRIMARY KEY (id), 
    CONSTRAINT ck_submission_versions_version_number_positive CHECK (version_number >= 1), 
    CONSTRAINT fk_submission_versions_created_by_users FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_submission_versions_submission_id_video_submissions FOREIGN KEY(submission_id) REFERENCES video_submissions (id) ON DELETE CASCADE, 
    CONSTRAINT submission_version_num UNIQUE (submission_id, version_number)
);

CREATE INDEX ix_submission_versions_normalized_url ON submission_versions (normalized_url);

CREATE INDEX ix_submission_versions_platform_video_id ON submission_versions (platform_video_id);

CREATE INDEX ix_submission_versions_submission_id ON submission_versions (submission_id);

CREATE TABLE video_metric_snapshots (
    submission_id UUID NOT NULL, 
    platform VARCHAR(24) NOT NULL, 
    platform_video_id VARCHAR(160), 
    metric_name VARCHAR(80) NOT NULL, 
    metric_value NUMERIC(18, 4), 
    captured_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    provider VARCHAR(80) NOT NULL, 
    verification_status VARCHAR(32) NOT NULL, 
    authorization_source VARCHAR(80) NOT NULL, 
    metric_definition_version VARCHAR(32) NOT NULL, 
    ingestion_key VARCHAR(255) NOT NULL, 
    ingested_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_video_metric_snapshots PRIMARY KEY (id), 
    CONSTRAINT ck_video_metric_snapshots_platform_valid CHECK (platform IN ('youtube', 'instagram', 'tiktok')), 
    CONSTRAINT ck_video_metric_snapshots_verification_status_valid CHECK (verification_status IN ('api_verified', 'creator_reported', 'admin_verified', 'unavailable', 'stale', 'demo_only')), 
    CONSTRAINT ck_video_metric_snapshots_metric_value_non_negative CHECK (metric_value IS NULL OR metric_value >= 0), 
    CONSTRAINT fk_video_metric_snapshots_submission_id_video_submissions FOREIGN KEY(submission_id) REFERENCES video_submissions (id) ON DELETE RESTRICT, 
    CONSTRAINT uq_video_metric_snapshots_ingestion_key UNIQUE (ingestion_key)
);

CREATE INDEX ix_metric_snapshots_lookup ON video_metric_snapshots (submission_id, metric_name, captured_at);

CREATE INDEX ix_video_metric_snapshots_captured_at ON video_metric_snapshots (captured_at);

CREATE INDEX ix_video_metric_snapshots_metric_name ON video_metric_snapshots (metric_name);

CREATE INDEX ix_video_metric_snapshots_platform ON video_metric_snapshots (platform);

CREATE INDEX ix_video_metric_snapshots_platform_video_id ON video_metric_snapshots (platform_video_id);

CREATE INDEX ix_video_metric_snapshots_submission_id ON video_metric_snapshots (submission_id);

CREATE INDEX ix_video_metric_snapshots_verification_status ON video_metric_snapshots (verification_status);

CREATE TABLE submission_reviews (
    submission_id UUID NOT NULL, 
    submission_version_id UUID NOT NULL, 
    reviewer_user_id UUID NOT NULL, 
    previous_status VARCHAR(32) NOT NULL, 
    new_status VARCHAR(32) NOT NULL, 
    comment TEXT, 
    reviewed_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_submission_reviews PRIMARY KEY (id), 
    CONSTRAINT ck_submission_reviews_new_status_valid CHECK (new_status IN ('submitted', 'under_review', 'changes_requested', 'approved', 'rejected')), 
    CONSTRAINT ck_submission_reviews_previous_status_valid CHECK (previous_status IN ('submitted', 'under_review', 'changes_requested', 'approved', 'rejected')), 
    CONSTRAINT fk_submission_reviews_reviewer_user_id_users FOREIGN KEY(reviewer_user_id) REFERENCES users (id) ON DELETE RESTRICT, 
    CONSTRAINT fk_submission_reviews_submission_id_video_submissions FOREIGN KEY(submission_id) REFERENCES video_submissions (id) ON DELETE CASCADE, 
    CONSTRAINT fk_submission_reviews_submission_version_id_submission_versions FOREIGN KEY(submission_version_id) REFERENCES submission_versions (id) ON DELETE RESTRICT
);

CREATE INDEX ix_submission_reviews_submission_id ON submission_reviews (submission_id);

INSERT INTO alembic_version (version_num) VALUES ('897e6e30df3b') RETURNING alembic_version.version_num;

-- Running upgrade 897e6e30df3b -> 0002_auth_tokens

CREATE TABLE auth_tokens (
    user_id UUID NOT NULL, 
    purpose VARCHAR(32) NOT NULL, 
    token_hash VARCHAR(128) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    consumed_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_auth_tokens PRIMARY KEY (id), 
    CONSTRAINT ck_auth_tokens_purpose_valid CHECK (purpose IN ('email_verification', 'password_reset')), 
    CONSTRAINT fk_auth_tokens_user_id_users FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT uq_auth_tokens_token_hash UNIQUE (token_hash)
);

CREATE UNIQUE INDEX ix_auth_tokens_token_hash ON auth_tokens (token_hash);

CREATE INDEX ix_auth_tokens_user_id ON auth_tokens (user_id);

CREATE INDEX ix_auth_tokens_user_purpose ON auth_tokens (user_id, purpose);

UPDATE alembic_version SET version_num='0002_auth_tokens' WHERE alembic_version.version_num = '897e6e30df3b';

-- Running upgrade 0002_auth_tokens -> 0003_bio_verification

ALTER TABLE social_accounts ADD COLUMN bio_verification_code VARCHAR(64);

ALTER TABLE social_accounts ADD COLUMN bio_verification_status VARCHAR(32) DEFAULT 'pending_bio' NOT NULL;

ALTER TABLE social_accounts ADD COLUMN bio_verified_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE social_accounts ADD COLUMN bio_verified_method VARCHAR(32);

ALTER TABLE social_accounts ADD CONSTRAINT uq_social_accounts_bio_verification_code UNIQUE (bio_verification_code);

ALTER TABLE video_submissions ADD COLUMN owner_channel_id VARCHAR(160);

ALTER TABLE video_submissions ADD COLUMN ownership_status VARCHAR(32) DEFAULT 'unchecked' NOT NULL;

ALTER TABLE video_submissions ADD COLUMN last_stats_sync_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE video_submissions ADD COLUMN last_stats_sync_status VARCHAR(32);

UPDATE alembic_version SET version_num='0003_bio_verification' WHERE alembic_version.version_num = '0002_auth_tokens';

-- Running upgrade 0003_bio_verification -> 0004_org_creator_bans

CREATE TABLE organization_creator_bans (
    organization_id UUID NOT NULL, 
    creator_user_id UUID NOT NULL, 
    banned_by UUID, 
    reason TEXT NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    id UUID NOT NULL, 
    CONSTRAINT pk_organization_creator_bans PRIMARY KEY (id), 
    CONSTRAINT fk_organization_creator_bans_organization_id_organizations FOREIGN KEY(organization_id) REFERENCES organizations (id) ON DELETE CASCADE, 
    CONSTRAINT fk_organization_creator_bans_creator_user_id_users FOREIGN KEY(creator_user_id) REFERENCES users (id) ON DELETE CASCADE, 
    CONSTRAINT fk_organization_creator_bans_banned_by_users FOREIGN KEY(banned_by) REFERENCES users (id) ON DELETE SET NULL, 
    CONSTRAINT org_creator_ban UNIQUE (organization_id, creator_user_id)
);

CREATE INDEX ix_organization_creator_bans_organization_id ON organization_creator_bans (organization_id);

CREATE INDEX ix_organization_creator_bans_creator_user_id ON organization_creator_bans (creator_user_id);

UPDATE alembic_version SET version_num='0004_org_creator_bans' WHERE alembic_version.version_num = '0003_bio_verification';

COMMIT;

