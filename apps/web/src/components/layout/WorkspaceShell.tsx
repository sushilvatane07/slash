import Link from "next/link";
import type { ReactNode } from "react";
import { SignOutButton } from "./SignOutButton";

export interface NavItem {
  href: string;
  label: string;
}

export interface WorkspaceShellProps {
  workspaceLabel: string;
  title: string;
  navItems: NavItem[];
  activePath: string;
  children: ReactNode;
}

export function WorkspaceShell({
  workspaceLabel,
  title,
  navItems,
  activePath,
  children,
}: WorkspaceShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-canvas md:flex-row">
      <aside className="flex w-full flex-col border-b border-border bg-surface md:w-60 md:shrink-0 md:border-b-0 md:border-r">
        <div className="border-b border-border px-4 py-4">
          <Link href="/" className="text-sm font-semibold tracking-wider text-ink">
            SLASH
          </Link>
          <p className="mt-0.5 text-xs text-muted">{workspaceLabel}</p>
        </div>
        <nav aria-label={`${workspaceLabel} navigation`} className="flex flex-wrap gap-1 p-2 md:flex-1 md:flex-col">
          {navItems.map((item) => {
            const isActive = activePath === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className={
                  isActive
                    ? "rounded-control bg-accent-subtle px-3 py-2 text-sm font-medium text-accent"
                    : "rounded-control px-3 py-2 text-sm font-medium text-muted hover:bg-canvas hover:text-ink"
                }
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-border p-3">
          <SignOutButton className="w-full justify-start" />
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="border-b border-border bg-surface px-4 py-4 md:px-6">
          <h1 className="text-lg font-semibold text-ink">{title}</h1>
        </header>
        <main id="main-content" className="flex-1 p-4 md:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
