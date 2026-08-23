"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { motion, MotionConfig } from "framer-motion";
import { AdminShell } from "@/components/layout/AdminShell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { EmptyState } from "@/components/degradation/EmptyState";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import { useAuthHydrated } from "@/store/useAuthHydrated";
import type { Hackathon } from "@/lib/types";

export default function NewHackathonPage() {
  const router = useRouter();
  const hasHydrated = useAuthHydrated();
  const token = useAuthStore((state) => state.token);
  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [maxSubmissions, setMaxSubmissions] = React.useState(100);
  const [showRankingsEarly, setShowRankingsEarly] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    if (!hasHydrated) return;
    if (!token) router.replace("/auth/login");
  }, [hasHydrated, token, router]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const hackathon = await api.post<Hackathon>("/api/v1/hackathons", {
        title,
        description: description || null,
        max_submissions: maxSubmissions,
        settings: { show_rankings_before_finalization: showRankingsEarly },
      });
      router.push(`/admin/hackathons/${hackathon.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
      setSubmitting(false);
    }
  };

  return (
    <AdminShell>
      <MotionConfig reducedMotion="user">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: [0.2, 0.8, 0.2, 1] }}
      >
      <h1 className="font-display text-[32px] font-bold leading-[1.15] tracking-[-0.02em] text-txt-hi">
        Create hackathon
      </h1>
      <p className="mt-s2 max-w-[52ch] font-prose text-[13px] leading-[1.5] text-txt-mid">
        Starts as a draft. Add judging criteria next, then open it for submissions when you&apos;re ready.
      </p>

      <form onSubmit={handleSubmit} className="mt-s6 flex max-w-[480px] flex-col gap-s4">
        <div className="flex flex-col gap-s2">
          <Label htmlFor="title">Title</Label>
          <Input
            id="title"
            required
            maxLength={255}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="AI Hackathon 2026"
          />
        </div>

        <div className="flex flex-col gap-s2">
          <Label htmlFor="description">Description</Label>
          <textarea
            id="description"
            rows={4}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="What are participants building, and for whom?"
            className="flex w-full rounded-2xl border-2 border-rule bg-ink-50 px-s4 py-s2 font-prose text-[15px] text-txt-hi placeholder:text-txt-lo transition-colors duration-base ease-evalon hover:border-rule-strong focus-visible:outline-none focus-visible:border-pop focus-visible:ring-2 focus-visible:ring-pop-wash"
          />
        </div>

        <div className="flex flex-col gap-s2">
          <Label htmlFor="max_submissions">Max submissions</Label>
          <Input
            id="max_submissions"
            type="number"
            min={1}
            required
            value={maxSubmissions}
            onChange={(event) => setMaxSubmissions(Number(event.target.value))}
          />
        </div>

        <label className="flex items-center gap-s2 font-prose text-[13px] text-txt-mid">
          <input
            type="checkbox"
            checked={showRankingsEarly}
            onChange={(event) => setShowRankingsEarly(event.target.checked)}
            className="h-4 w-4 rounded-sm border-rule accent-pop"
          />
          Show rankings to participants before finalizing
        </label>

        {error && (
          <div className="mt-s2">
            <EmptyState title="Couldn't create hackathon" message={error} tone="fail" />
          </div>
        )}

        <Button type="submit" disabled={submitting || !title.trim()}>
          {submitting ? "Creating…" : "Create hackathon"}
        </Button>
      </form>
      </motion.div>
      </MotionConfig>
    </AdminShell>
  );
}
