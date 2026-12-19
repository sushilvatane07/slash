import {
  AlertCircle,
  CheckCircle2,
  Clock,
  MinusCircle,
  XCircle,
} from "lucide-react";
import { cn } from "@/lib/cn";

export type StatusTone = "neutral" | "info" | "success" | "warning" | "danger";

export interface StatusIndicatorProps {
  label: string;
  tone?: StatusTone;
  className?: string;
}

const toneClasses: Record<StatusTone, string> = {
  neutral: "bg-canvas text-muted border-border",
  info: "bg-accent-subtle text-accent border-accent/25",
  success: "bg-success-subtle text-success border-success/25",
  warning: "bg-warning-subtle text-warning border-warning/25",
  danger: "bg-danger-subtle text-danger border-danger/25",
};

function StatusIcon({ tone }: { tone: StatusTone }) {
  const iconClass = "h-3.5 w-3.5 shrink-0";
  switch (tone) {
    case "success":
      return <CheckCircle2 className={iconClass} strokeWidth={1.75} aria-hidden="true" />;
    case "warning":
      return <Clock className={iconClass} strokeWidth={1.75} aria-hidden="true" />;
    case "danger":
      return <XCircle className={iconClass} strokeWidth={1.75} aria-hidden="true" />;
    case "info":
      return <AlertCircle className={iconClass} strokeWidth={1.75} aria-hidden="true" />;
    default:
      return <MinusCircle className={iconClass} strokeWidth={1.75} aria-hidden="true" />;
  }
}

export function StatusIndicator({ label, tone = "neutral", className }: StatusIndicatorProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-control border px-2 py-0.5 text-xs font-medium",
        toneClasses[tone],
        className,
      )}
    >
      <StatusIcon tone={tone} />
      <span>{label}</span>
    </span>
  );
}
