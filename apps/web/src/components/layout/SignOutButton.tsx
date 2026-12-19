"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { LogOut } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { apiRequest } from "@/lib/auth-client";

export function SignOutButton({ className }: { className?: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  async function handleSignOut() {
    setLoading(true);
    await apiRequest("/auth/logout", { method: "POST" });
    setLoading(false);
    router.push("/");
    router.refresh();
  }

  return (
    <Button
      type="button"
      variant="secondary"
      size="sm"
      disabled={loading}
      onClick={handleSignOut}
      className={className}
    >
      <LogOut className="h-4 w-4" strokeWidth={1.75} aria-hidden="true" />
      <span>{loading ? "Signing out..." : "Sign out"}</span>
    </Button>
  );
}
