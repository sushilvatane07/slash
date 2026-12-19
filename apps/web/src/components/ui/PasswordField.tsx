"use client";

import { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { FormField, Input } from "./FormControls";

export interface PasswordFieldProps {
  id: string;
  name: string;
  label: string;
  autoComplete: "current-password" | "new-password";
  value: string;
  onChange: (value: string) => void;
  minLength?: number;
  helperText?: string;
  required?: boolean;
}

export function PasswordField({
  id,
  name,
  label,
  autoComplete,
  value,
  onChange,
  minLength,
  helperText,
  required = true,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);

  return (
    <FormField id={id} label={label} required={required} helperText={helperText}>
      <div className="relative">
        <Input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          autoComplete={autoComplete}
          required={required}
          minLength={minLength}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          aria-describedby={helperText ? `${id}-help` : undefined}
          className="pr-12"
        />
        <button
          type="button"
          aria-pressed={visible}
          aria-label={visible ? "Hide password" : "Show password"}
          onClick={() => setVisible((prev) => !prev)}
          className="absolute inset-y-0 right-0 flex min-w-[44px] items-center justify-center rounded-r-control text-muted hover:text-ink"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
          )}
        </button>
      </div>
    </FormField>
  );
}
