import type { NavItem } from "./WorkspaceShell";

export const CREATOR_NAV: NavItem[] = [
  { href: "/creator/dashboard", label: "Dashboard" },
  { href: "/creator/campaigns", label: "Discover campaigns" },
  { href: "/creator/applications", label: "Applications" },
  { href: "/creator/active-campaigns", label: "Active campaigns" },
  { href: "/creator/submissions", label: "Submissions" },
  { href: "/creator/social-accounts", label: "Social accounts" },
  { href: "/creator/profile", label: "Profile" },
  { href: "/creator/settings", label: "Settings" },
];

export const AGENCY_NAV: NavItem[] = [
  { href: "/agency/dashboard", label: "Dashboard" },
  { href: "/agency/campaigns", label: "Campaigns" },
  { href: "/agency/campaigns/new", label: "New campaign" },
  { href: "/agency/applications", label: "Applications" },
  { href: "/agency/participants", label: "Participants" },
  { href: "/agency/submissions", label: "Submissions" },
  { href: "/agency/analytics", label: "Analytics" },
  { href: "/agency/organization", label: "Organization" },
  { href: "/agency/settings", label: "Settings" },
];

export const ADMIN_NAV: NavItem[] = [
  { href: "/admin/dashboard", label: "Dashboard" },
  { href: "/admin/agencies", label: "Agencies" },
  { href: "/admin/users", label: "Users" },
  { href: "/admin/campaigns", label: "Campaigns" },
  { href: "/admin/reports", label: "Abuse reports" },
  { href: "/admin/audit-logs", label: "Audit logs" },
  { href: "/admin/integrations", label: "Integrations" },
  { href: "/admin/system-health", label: "System health" },
];
