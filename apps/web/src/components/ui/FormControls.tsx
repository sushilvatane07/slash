import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/cn";

export interface FormFieldProps {
  id: string;
  label: string;
  required?: boolean;
  helperText?: string;
  error?: string;
  children: ReactNode;
}

export function FormField({ id, label, required, helperText, error, children }: FormFieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium text-ink">
        {label}
        {required ? (
          <span aria-hidden="true" className="ml-1 text-danger">
            *
          </span>
        ) : null}
      </label>
      {children}
      {helperText ? (
        <p id={`${id}-help`} className="text-xs text-muted">
          {helperText}
        </p>
      ) : null}
      {error ? (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-danger">
          {error}
        </p>
      ) : null}
    </div>
  );
}

const controlBase =
  "w-full min-h-[44px] rounded-control border border-border-strong bg-surface px-3 py-2 text-ink placeholder:text-muted-subtle disabled:bg-canvas disabled:text-muted";

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(controlBase, className)} {...props} />;
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(controlBase, "min-h-[96px] resize-y", className)} {...props} />;
}

export function Select({ className, children, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={cn(controlBase, "pr-8", className)} {...props}>
      {children}
    </select>
  );
}

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  id: string;
  label: ReactNode;
}

export function Checkbox({ id, label, className, ...props }: CheckboxProps) {
  return (
    <div className="flex min-h-[44px] items-start gap-2.5">
      <input
        id={id}
        type="checkbox"
        className={cn(
          "mt-1 h-4 w-4 rounded-[2px] border border-border-strong accent-accent",
          className,
        )}
        {...props}
      />
      <label htmlFor={id} className="text-sm text-ink leading-snug">
        {label}
      </label>
    </div>
  );
}
