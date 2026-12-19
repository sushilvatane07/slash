import type { ReactNode } from "react";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";
import { cn } from "@/lib/cn";

export interface MetricCardProps {
  label: string;
  value: string | number | null;
  source: string;
  freshness?: string;
  unavailableReason?: string;
  className?: string;
}

export function MetricCard({
  label,
  value,
  source,
  freshness,
  unavailableReason = "Data unavailable",
  className,
}: MetricCardProps) {
  const isAvailable = value !== null && value !== undefined;
  return (
    <div
      className={cn(
        "rounded-card border border-border bg-surface p-4 shadow-card",
        className,
      )}
    >
      <p className="text-xs font-medium uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
        {isAvailable ? value : <span className="text-base font-medium text-muted">{unavailableReason}</span>}
      </p>
      <dl className="mt-3 space-y-0.5 border-t border-border pt-2 text-xs text-muted">
        <div className="flex justify-between gap-2">
          <dt>Source</dt>
          <dd className="text-right text-ink">{source}</dd>
        </div>
        {freshness ? (
          <div className="flex justify-between gap-2">
            <dt>Freshness</dt>
            <dd className="text-right text-ink">{freshness}</dd>
          </div>
        ) : null}
      </dl>
    </div>
  );
}

export interface EmptyStateProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-card border border-border bg-surface px-6 py-12 text-center">
      <Inbox className="h-6 w-6 text-muted" strokeWidth={1.75} aria-hidden="true" />
      <h2 className="mt-3 text-base font-semibold text-ink">{title}</h2>
      <p className="mt-1 max-w-md text-sm text-muted">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export interface ErrorStateProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function ErrorState({ title, description, action }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-card border border-danger/30 bg-danger-subtle px-6 py-10 text-center"
    >
      <AlertTriangle className="h-6 w-6 text-danger" strokeWidth={1.75} aria-hidden="true" />
      <h2 className="mt-3 text-base font-semibold text-ink">{title}</h2>
      <p className="mt-1 max-w-md text-sm text-muted">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-2 rounded-card border border-border bg-surface px-6 py-10 text-sm text-muted"
    >
      <Loader2 className="h-4 w-4 animate-spin" strokeWidth={1.75} aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
