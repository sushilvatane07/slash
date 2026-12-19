import Link from "next/link";
import type { ReactNode } from "react";

export function AuthLayoutShell({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <div className="flex min-h-screen flex-col bg-canvas">
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 md:px-6">
          <Link href="/" className="text-base font-semibold tracking-wider text-ink">
            SLASH
          </Link>
          <Link href="/campaigns" className="text-sm font-medium text-muted hover:text-ink">
            Browse campaigns
          </Link>
        </div>
      </header>
      <main id="main-content" className="mx-auto w-full max-w-md flex-1 px-4 py-10">
        <div className="rounded-card border border-border bg-surface p-6 shadow-card">
          <h1 className="text-xl font-semibold text-ink">{title}</h1>
          {subtitle ? <p className="mt-1 text-sm text-muted">{subtitle}</p> : null}
          <div className="mt-6">{children}</div>
          {footer ? <div className="mt-6 border-t border-border pt-4 text-sm text-muted">{footer}</div> : null}
        </div>
      </main>
    </div>
  );
}
