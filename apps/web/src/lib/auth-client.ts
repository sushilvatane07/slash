import { API_BASE_URL } from "./api-client";

export interface ApiCallResult<T> {
  ok: boolean;
  status: number;
  data?: T;
  errorMessage?: string;
}

export interface UserSummary {
  id: string;
  email: string;
  role: "creator" | "agency" | "admin";
  status: string;
  email_verified: boolean;
  email_verified_at: string | null;
  onboarding_completed: boolean;
  creator_profile?: {
    id: string;
    display_name: string;
    bio: string | null;
    country_code: string | null;
    niches: string[];
  } | null;
  organization?: {
    id: string;
    legal_name: string;
    slug: string;
    website: string | null;
    business_email: string;
    contact_person: string;
    description: string | null;
    verification_status: string;
    verification_comment: string | null;
  } | null;
}

export interface AuthSessionPayload {
  access_token: string;
  token_type: "bearer";
  expires_in_minutes: number;
  user: UserSummary;
  verification_email_status: "sent" | "unconfigured" | "not_applicable";
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<ApiCallResult<T>> {
  const baseUrl = typeof window !== "undefined" ? "/api/v1" : API_BASE_URL;
  try {
    const res = await fetch(`${baseUrl}${path}`, {
      ...options,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });
    const text = await res.text();
    const json = text ? (JSON.parse(text) as Record<string, unknown>) : null;
    if (!res.ok) {
      const errObj = json?.error as { message?: string } | undefined;
      return {
        ok: false,
        status: res.status,
        errorMessage: errObj?.message ?? "Request failed. Please check your input and try again.",
      };
    }
    return {
      ok: true,
      status: res.status,
      data: json as T,
    };
  } catch {
    return {
      ok: false,
      status: 0,
      errorMessage: "Unable to reach the API server. Verify that the backend service is running.",
    };
  }
}
