# Role and Permission Matrix

Roles are stored in PostgreSQL (`users.role`) and derived strictly server-side from verified authentication identity. Client-supplied roles are ignored. Administrator accounts are invitation-only.

| Capability | Public | Creator | Agency (unverified) | Agency (verified) | Admin |
|---|---|---|---|---|---|
| View published/active public campaigns | Yes | Yes | Yes | Yes | Yes |
| Register / verify email / reset password | Yes | Yes | Yes | Yes | Invite-only |
| Edit own creator profile and social accounts | No | Own | No | No | Read/moderate |
| Apply to campaign / withdraw pending | No | Own | No | No | No |
| Manage own agency organization profile | No | No | Own org | Own org | Verify/suspend/view |
| Create/edit draft campaign | No | No | Own org | Own org | Moderate |
| Publish / pause / complete campaign | No | No | Denied | Own org | Moderate |
| View campaign applications | No | Own | Own org (read) | Own org | Read/moderate |
| Accept / reject application | No | No | Denied | Own org | Denied (use moderation) |
| Submit / resubmit video URL | No | Accepted campaigns | No | No | No |
| Review submission / request revision / approve | No | No | Denied | Own org | Moderate |
| View performance metrics | Public info only | Own submissions & authorized channel | Denied for private | Own org campaigns | Aggregated/audited |
| Agency verification, abuse reports, audit logs, health | No | No | No | No | Yes |
| Cross-tenant agency/creator private data | No | Denied | Denied | Denied | Audited only |
