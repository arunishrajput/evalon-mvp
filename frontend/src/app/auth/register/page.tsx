"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthShell } from "@/components/layout/AuthShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import type { TokenResponse, UserRole } from "@/lib/types";
import { cn } from "@/lib/utils";

const ROLE_OPTIONS: { value: UserRole; label: string }[] = [
  { value: "participant", label: "Participant" },
  { value: "admin", label: "Organizer" },
];

export default function RegisterPage() {
  const router = useRouter();
  const setSession = useAuthStore((state) => state.setSession);
  const [fullName, setFullName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [role, setRole] = React.useState<UserRole>("participant");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await api.post<TokenResponse>(
        "/api/v1/auth/register",
        { full_name: fullName || null, email, password, role },
        { auth: false },
      );
      setSession(response.access_token, response.user);
      router.push("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell title="Register">
      <form onSubmit={handleSubmit} className="mt-s6 flex flex-col gap-s4">
        <div className="flex flex-col gap-s2">
          <Label htmlFor="full_name">Name</Label>
          <Input id="full_name" value={fullName} onChange={(event) => setFullName(event.target.value)} />
        </div>
        <div className="flex flex-col gap-s2">
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
        </div>
        <div className="flex flex-col gap-s2">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        <div className="flex flex-col gap-s2">
          <Label>Registering as</Label>
          <div className="flex gap-s2">
            {ROLE_OPTIONS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => setRole(option.value)}
                className={cn(
                  "flex-1 rounded-chip border-2 px-s3 py-s2 font-prose text-[13px] font-medium transition-all duration-base ease-evalon",
                  role === option.value
                    ? "border-pop bg-pop text-txt-inv shadow-[2px_2px_0_0_var(--pop2-glow)]"
                    : "border-rule text-txt-mid hover:border-rule-strong hover:text-txt-hi",
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>
        {error && <p className="font-prose text-[13px] text-fail">{error}</p>}
        <Button type="submit" disabled={submitting}>
          {submitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-s4 font-prose text-[13px] text-txt-mid">
        Already have an account?{" "}
        <Link href="/auth/login" className="font-semibold text-pop-dim hover:underline">
          Log in
        </Link>
      </p>
    </AuthShell>
  );
}
