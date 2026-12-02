import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ChevronLeft, ChevronRight, ExternalLink, Info, Layers, NotebookText, RotateCcw, ScrollText } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import { Markdown } from "@/components/study/Markdown";
import { GroundingNote, StatusBadge } from "@/components/study/Status";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { TabPanel, Tabs } from "@/components/ui/Navigation";
import { toast } from "@/components/ui/Toast";
import {
  errorMessage,
  get,
  localToday,
  post,
  type FlashcardsResource,
  type ResourceKind,
  type RevisionItem,
  type RevisionNotesResource,
  type RevisionOverview,
  type ReviewRating,
  type SummaryResource,
} from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn, timeAgo } from "@/lib/utils";

function formatDate(iso: string) {
  return new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}

/** Mirrors backend/services/planner.review so the student sees the outcome before choosing. */
function nextInterval(rating: ReviewRating, step: number, intervals: number[]) {
  const last = intervals.length - 1;
  if (rating === "again") return 1;
  if (rating === "hard") return Math.max(1, Math.floor(intervals[Math.min(step, last)] / 2) || 1);
  if (rating === "good") return intervals[Math.min(step + 1, last)];
  return intervals[Math.min(step + 2, last)];
}

const RATINGS: { value: ReviewRating; label: string; hint: string; className: string }[] = [
  { value: "again", label: "Again", hint: "I couldn't recall it", className: "border-danger/40 hover:bg-danger/10" },
  { value: "hard", label: "Hard", hint: "Recalled with difficulty", className: "border-amber/40 hover:bg-amber-soft" },
  { value: "good", label: "Good", hint: "Recalled it correctly", className: "border-success/40 hover:bg-success/10" },
  { value: "easy", label: "Easy", hint: "Knew it instantly", className: "border-primary/40 hover:bg-primary-soft" },
];

function days(n: number) {
  return `${n} day${n === 1 ? "" : "s"}`;
}

export default function Revision() {
  const today = localToday();
  const q = useQuery({ queryKey: keys.revision, queryFn: () => get<RevisionOverview>("/revision", { today }) });
  const [active, setActive] = useState<RevisionItem | null>(null);

  if (active && q.data) return <RevisionSession item={active} intervals={q.data.intervals} onExit={() => setActive(null)} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Revision"
        description="Topics come back for revision on a spaced schedule, and whenever you mark them confusing or a practice score is low."
      />
      {q.isPending ? (
        <div className="space-y-3">
          <Skeleton className="h-24" />
          <Skeleton className="h-40" />
        </div>
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
          <div className="min-w-0 space-y-6">
            <Card>
              <CardHeader title="Due now" description={q.data.due.length ? `${q.data.due.length} topic${q.data.due.length > 1 ? "s" : ""} to revise` : undefined} icon={<RotateCcw />} />
              <CardBody className="pt-3">
                {q.data.due.length ? (
                  <ul className="divide-y divide-border">
                    {q.data.due.map((r) => (
                      <li key={r.topic_id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center">
                        <div className="min-w-0 flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-medium">{r.title}</span>
                            <StatusBadge status={r.status} />
                          </div>
                          <p className="text-xs text-muted-foreground">
                            {r.subject_name} · {r.unit_title}
                            {r.last_reviewed_at ? ` · last revised ${timeAgo(r.last_reviewed_at)}` : " · not revised yet"}
                            {r.interval_days ? ` · interval ${days(r.interval_days)}` : ""}
                          </p>
                          <p className="text-xs text-foreground/80">Why: {r.why}</p>
                        </div>
                        <div className="flex shrink-0 gap-1">
                          <Button asChild size="sm" variant="ghost">
                            <Link to={`/app/topics/${r.topic_id}`}>Open topic</Link>
                          </Button>
                          <Button size="sm" onClick={() => setActive(r)}>
                            Revise
                          </Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState
                    icon={<RotateCcw />}
                    title="Nothing to revise right now"
                    description="When you mark a topic as understood it is scheduled for revision automatically."
                    className="border-0 py-6"
                  />
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader title="Upcoming" description="Scheduled revisions, soonest first" />
              <CardBody className="pt-3">
                {q.data.upcoming.length ? (
                  <ul className="divide-y divide-border">
                    {q.data.upcoming.map((r) => (
                      <li key={r.topic_id} className="flex items-center justify-between gap-3 py-2.5">
                        <Link to={`/app/topics/${r.topic_id}`} className="min-w-0 hover:underline">
                          <span className="block truncate text-sm font-medium">{r.title}</span>
                          <span className="block truncate text-xs text-muted-foreground">{r.subject_name}</span>
                        </Link>
                        <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{r.due_date ? formatDate(r.due_date) : "-"}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">No upcoming revisions scheduled.</p>
                )}
              </CardBody>
            </Card>

            {q.data.recent.length > 0 && (
              <Card>
                <CardHeader title="Recently revised" />
                <CardBody className="pt-3">
                  <ul className="divide-y divide-border">
                    {q.data.recent.map((r) => (
                      <li key={r.topic_id} className="flex items-center justify-between gap-3 py-2.5">
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">{r.title}</span>
                          <span className="block truncate text-xs text-muted-foreground">
                            {r.subject_name} · {r.last_reviewed_at ? timeAgo(r.last_reviewed_at) : ""}
                            {r.last_rating ? ` · rated ${r.last_rating}` : ""}
                          </span>
                        </span>
                        <span className="shrink-0 text-xs text-muted-foreground">next {r.due_date ? formatDate(r.due_date) : "-"}</span>
                      </li>
                    ))}
                  </ul>
                </CardBody>
              </Card>
            )}
          </div>

          <Card className="h-fit">
            <CardHeader title="How spaced revision works" icon={<Info />} />
            <CardBody className="space-y-3 pt-3 text-sm text-muted-foreground">
              <p>
                After you understand a topic it comes back after{" "}
                <strong className="text-foreground">{q.data.intervals.map((d) => days(d)).join(", ")}</strong> — each successful revision moves it one step further.
              </p>
              <ul className="space-y-1">
                <li><strong className="text-foreground">Again</strong> — back to the start, due tomorrow.</li>
                <li><strong className="text-foreground">Hard</strong> — stays on the same step, shorter gap.</li>
                <li><strong className="text-foreground">Good</strong> — next step.</li>
                <li><strong className="text-foreground">Easy</strong> — skips a step.</li>
              </ul>
              <p>
                You can change the intervals in <Link to="/app/settings" className="text-violet-ink underline">Settings</Link>.
              </p>
            </CardBody>
          </Card>
        </div>
      )}
    </div>
  );
}

function useResource<K extends ResourceKind, T>(topicId: number, kind: K, enabled: boolean) {
  return useQuery({ queryKey: keys.resource(topicId, kind), queryFn: () => get<T>(`/topics/${topicId}/resources/${kind}`), enabled });
}

function RevisionSession({ item, intervals, onExit }: { item: RevisionItem; intervals: number[]; onExit: () => void }) {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"revision_notes" | "flashcards" | "summary">("revision_notes");
  const notes = useResource<"revision_notes", RevisionNotesResource>(item.topic_id, "revision_notes", tab === "revision_notes");
  const cards = useResource<"flashcards", FlashcardsResource>(item.topic_id, "flashcards", tab === "flashcards");
  const summary = useResource<"summary", SummaryResource>(item.topic_id, "summary", tab === "summary");
  const step = item.step ?? 0;

  const review = useMutation({
    mutationFn: (rating: ReviewRating) =>
      post<{ due_date: string; interval_days: number; reason: string }>(`/revision/${item.topic_id}/review`, { rating }, { today: localToday() }),
    onSuccess: (r) => {
      invalidateLearning(qc);
      toast.success(`Next revision on ${formatDate(r.due_date)}`, { description: r.reason });
      onExit();
    },
    onError: (e) => toast.error("Couldn't save the review", { description: errorMessage(e) }),
  });

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Button variant="ghost" size="sm" onClick={onExit}>
          <ArrowLeft /> All revisions
        </Button>
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">Revise: {item.title}</h1>
          <StatusBadge status={item.status} />
        </div>
        <p className="text-sm text-muted-foreground">
          {item.subject_name} · {item.unit_title} · {item.why}
        </p>
      </div>

      <Card>
        <CardBody>
          <Tabs
            value={tab}
            onValueChange={(v) => setTab(v as typeof tab)}
            tabs={[
              { value: "revision_notes", label: "Quick notes", icon: <NotebookText /> },
              { value: "flashcards", label: "Flashcards", icon: <Layers /> },
              { value: "summary", label: "Summary", icon: <ScrollText /> },
            ]}
          >
            <TabPanel value="revision_notes">
              <ResourceShell q={notes}>
                {(d) => (
                  <>
                    <Markdown text={d.notes} />
                    <GroundingNote grounding={d.grounding} generator={d.generator} />
                  </>
                )}
              </ResourceShell>
            </TabPanel>
            <TabPanel value="flashcards">
              <ResourceShell q={cards}>{(d) => <Flashcards data={d} />}</ResourceShell>
            </TabPanel>
            <TabPanel value="summary">
              <ResourceShell q={summary}>
                {(d) => (
                  <div className="space-y-3">
                    <Markdown text={d.summary} />
                    {d.key_points.length > 0 && (
                      <ul className="list-disc space-y-1 pl-5 text-sm">
                        {d.key_points.map((p, i) => <li key={i}>{p}</li>)}
                      </ul>
                    )}
                    <GroundingNote grounding={d.grounding} generator={d.generator} />
                  </div>
                )}
              </ResourceShell>
            </TabPanel>
          </Tabs>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="How well did you recall it?" description="Be honest — this decides when the topic comes back." />
        <CardBody className="space-y-3">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {RATINGS.map((r) => {
              const n = nextInterval(r.value, step, intervals);
              return (
                <button
                  key={r.value}
                  type="button"
                  disabled={review.isPending}
                  onClick={() => review.mutate(r.value)}
                  className={cn("flex flex-col items-start gap-0.5 rounded-lg border bg-surface px-3 py-2.5 text-left transition-colors disabled:opacity-50", r.className)}
                >
                  <span className="text-sm font-semibold">{r.label}</span>
                  <span className="text-xs text-muted-foreground">{r.hint}</span>
                  <span className="text-xs font-medium text-foreground/80">Next in {days(n)}</span>
                </button>
              );
            })}
          </div>
          <Button asChild variant="ghost" size="sm">
            <Link to={`/app/topics/${item.topic_id}`}>
              <ExternalLink /> Open the full topic page
            </Link>
          </Button>
        </CardBody>
      </Card>
    </div>
  );
}

function ResourceShell<T extends { empty: boolean; notice: string | null }>({
  q,
  children,
}: {
  q: { isPending: boolean; isError: boolean; error: unknown; data?: T; refetch: () => unknown };
  children: (d: T) => ReactNode;
}) {
  if (q.isPending) return <Skeleton className="h-40" />;
  if (q.isError || !q.data) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (q.data.empty)
    return <p className="rounded-lg bg-surface-2 px-4 py-6 text-center text-sm text-muted-foreground">{q.data.notice ?? "Nothing to show yet."}</p>;
  return <div className="space-y-3">{children(q.data)}</div>;
}

function Flashcards({ data }: { data: FlashcardsResource }) {
  const [i, setI] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const card = data.cards[i];
  if (!card) return <p className="text-sm text-muted-foreground">No flashcards yet.</p>;
  const go = (d: number) => {
    setI((v) => (v + d + data.cards.length) % data.cards.length);
    setFlipped(false);
  };
  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={() => setFlipped((f) => !f)}
        aria-label={flipped ? "Show question" : "Show answer"}
        className="flex min-h-48 w-full flex-col items-center justify-center gap-2 rounded-xl border border-border bg-surface-2 px-6 py-8 text-center transition-colors hover:border-[var(--line-strong)]"
      >
        <span className="text-xs font-medium text-muted-foreground">{flipped ? "Answer" : "Question"}</span>
        <span className={cn("max-w-prose", flipped ? "text-sm leading-relaxed" : "text-base font-medium")}>{flipped ? card.back : card.front}</span>
        {!flipped && <span className="text-xs text-muted-foreground">Try to answer, then tap to check</span>}
      </button>
      <div className="flex items-center justify-between">
        <Button variant="ghost" size="sm" onClick={() => go(-1)} aria-label="Previous card">
          <ChevronLeft /> Prev
        </Button>
        <span className="text-xs tabular-nums text-muted-foreground">
          {i + 1} / {data.cards.length}
        </span>
        <Button variant="ghost" size="sm" onClick={() => go(1)} aria-label="Next card">
          Next <ChevronRight />
        </Button>
      </div>
      <GroundingNote grounding={data.grounding} generator={data.generator} />
    </div>
  );
}
