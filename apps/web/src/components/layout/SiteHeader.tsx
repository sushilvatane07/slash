import Link from "next/link";
import { getServerSessionUser } from "@/lib/server-auth";
import { SignOutButton } from "./SignOutButton";

const publicLinks = [
  { href: "/campaigns", label: "Campaigns" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

export async function SiteHeader() {
  const user = await getServerSessionUser();
  const dashboardHref =
    user?.role === "admin"
      ? "/admin/dashboard"
      : user?.role === "agency"
        ? "/agency/dashboard"
        : "/creator/dashboard";

  return (
    <header className="border-b border-border bg-surface">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 md:px-6">
        <div className="flex items-center gap-8">
          <Link
            href="/"
            className="text-base font-semibold tracking-wider text-ink"
            aria-label="SLASH Home"
          >
            SLASH
          </Link>
          <nav aria-label="Primary navigation" className="hidden items-center gap-6 md:flex">
            {publicLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="text-sm font-medium text-muted hover:text-ink"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          {user ? (
            <>
              <Link
                href={dashboardHref}
                className="inline-flex min-h-[36px] items-center justify-center rounded-control border border-accent bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Dashboard
              </Link>
              <SignOutButton />
            </>
          ) : (
            <>
              <Link
                href="/login"
                className="inline-flex min-h-[36px] items-center justify-center rounded-control border border-border-strong bg-surface px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
              >
                Sign in
              </Link>
              <Link
                href="/register"
                className="inline-flex min-h-[36px] items-center justify-center rounded-control border border-accent bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Register
              </Link>
            </>
          )}
        </div>
      </div>

      <nav
        aria-label="Mobile navigation"
        className="flex flex-wrap gap-4 border-t border-border px-4 py-2 md:hidden"
      >
        {publicLinks.map((link) => (
          <Link key={link.href} href={link.href} className="text-sm font-medium text-muted hover:text-ink">
            {link.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
