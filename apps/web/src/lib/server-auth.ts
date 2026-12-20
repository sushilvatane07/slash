import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { API_BASE_URL } from "./api-client";
import type { UserSummary } from "./auth-client";

const SESSION_COOKIE_NAME = process.env.SESSION_COOKIE_NAME ?? "slash_session";

/**
 * Server-side identity check for protected App Router pages.
 * Always validates the session against the backend API instead of trusting client state.
 */
export async function getServerSessionUser(): Promise<UserSummary | null> {
  const cookieStore = await cookies();
  const sessionCookie = cookieStore.get(SESSION_COOKIE_NAME);
  if (!sessionCookie?.value) {
    return null;
  }

  try {
    const res = await fetch(`${API_BASE_URL}/auth/me`, {
      headers: {
        Cookie: `${SESSION_COOKIE_NAME}=${sessionCookie.value}`,
      },
      cache: "no-store",
      signal: AbortSignal.timeout(10000),
    });
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as UserSummary;
  } catch {
    return null;
  }
}

export async function requireServerUser(allowedRoles?: Array<UserSummary["role"]>): Promise<UserSummary> {
  const user = await getServerSessionUser();
  if (!user) {
    redirect("/login");
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    redirect("/");
  }
  return user;
}
