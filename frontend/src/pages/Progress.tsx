import { useQuery } from "@tanstack/react-query";
import { BarChart3, ChevronDown, History } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ChartCard, ChartTooltip, axisProps, gridProps } from "@/components/charts/Chart";
import { StatusCounts, StatusStack } from "@/components/planning/StatusCounts";
import { StatusMenu } from "@/components/study/Status";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, ProgressBar, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { get, localToday, type ProgressData, type StudySession } from "@/lib/api";
import { formatMinutes } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn, timeAgo } from "@/lib/utils";

const EVENT_LABELS: Record<string, string> = {
  topic_opened: "Opened",
  explanation_viewed: "Read the lesson",
  example_requested: "Asked for an example",
  simplification_requested: "Asked for a simpler explanation",
  resource_viewed: "Studied a resource",
  material_viewed: "Viewed notes",
  doubt_asked: "Asked a doubt",
  marked_understood: "Marked understood",
  marked_confused: "Marked confusing",
  marked_learning: "Marked in progress",
  marked_needs_revision: "Marked for revision",
  marked_not_started: "Reset progress",
  revision_completed: "Revised",
  practice_completed: "Practice quiz",
  explanation_saved: "Saved an explanation",
  session_started: "Started a study session",
  task_done: "Completed a planned task",
  task_skipped: "Skipped a planned task",
  task_rescheduled: "Rescheduled a task",
  structure_saved: "Saved the syllabus structure",
};

const RESOURCE_LABELS: Record<string, string> = {
  summary: "summary",
  key_concepts: "key concepts",
  flashcards: "flashcards",
  mcq: "practice questions",
  short_answer: "short-answer questions",
  revision_notes: "revision notes",
};

function eventText(kind: string, detail: string) {
  const base = EVENT_LABELS[kind] ?? kind.replace(/_/g, " ");
  if (kind === "resource_viewed" && detail) return `Studied ${RESOURCE_LABELS[detail] ?? detail}`;
  if (kind === "practice_completed" && detail) return `Practice quiz: ${detail} correct`;
  if (kind === "revision_completed" && detail) return `Revised (rated ${detail})`;
  if (kind === "doubt_asked" && detail) return `Asked: “${detail.length > 80 ? `${detail.slice(0, 80)}…` : detail}”`;
  if (kind === "structure_saved" && detail) return `${base} (${detail})`;
  return base;
}

function shortDate(iso: string) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export default function Progress() {
  const today = localToday();
  const q = useQuery({ queryKey: keys.progress, queryFn: () => get<ProgressData | null>("/progress", { today }) });
  const sessions = useQuery({ queryKey: keys.sessions, queryFn: () => get<StudySession[]>("/sessions", { days: 30 }) });

  if (q.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-32" />
        <Skeleton className="h-64" />
      </div>
    );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data)
    return (
      <EmptyState
        icon={<BarChart3 />}
        title="No semester yet"
        description="Set up your semester and syllabus to start tracking progress."
        action={<Button asChild><Link to="/app/setup">Set up semester</Link></Button>}
      />
    );

  const d = q.data;
  const studied = d.daily.reduce((n, x) => n + x.minutes, 0);

  return (
    <div className="space-y-6">
      <PageHeader title="My progress" description={`${d.semester.name} · status is never set to “understood” automatically — you decide.`} />

      <Card>
        <CardBody className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <p className="text-sm text-muted-foreground">Syllabus covered</p>
              <p className="text-2xl font-semibold tabular-nums">{d.overall.completion_pct}%</p>
              <p className="text-xs text-muted-foreground">
                {d.overall.covered} of {d.overall.total} topics understood or revised
              </p>
            </div>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
              <Stat label="Study time" value={formatMinutes(d.totals.study_minutes)} />
              <Stat label="Practice accuracy" value={d.totals.practice_accuracy === null ? "No attempts" : `${d.totals.practice_accuracy}%`} />
              <Stat label="Doubts asked" value={String(d.totals.doubts_asked)} />
              <Stat label="Revisions" value={String(d.totals.revisions)} />
            </dl>
          </div>
          <StatusStack counts={d.overall.counts} className="h-2.5" />
          <StatusCounts counts={d.overall.counts} />
        </CardBody>
      </Card>

      <ChartCard
        title="Study activity"
        description={`Minutes of tracked study per day, last ${d.daily.length} days`}
        icon={<BarChart3 />}
        empty={studied === 0 ? "No study sessions recorded yet. Time is tracked while a topic page is open and visible." : undefined}
        table={{ columns: ["Date", "Minutes", "Sessions", "Activities"], rows: d.daily.map((x) => [shortDate(x.date), x.minutes, x.sessions, x.events]) }}
      >
        <div className="h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={d.daily} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
              <CartesianGrid {...gridProps} />
              <XAxis dataKey="date" {...axisProps} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
              <YAxis {...axisProps} allowDecimals={false} />
              <Tooltip
                cursor={{ fill: "var(--muted)" }}
                content={<ChartTooltip labelFormatter={(l) => shortDate(String(l))} formatter={(v) => `${v} min`} />}
              />
              <Bar dataKey="minutes" name="Studied" fill="var(--primary-base)" radius={[3, 3, 0, 0]} maxBarSize={22} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </ChartCard>

      <section className="space-y-3" aria-label="Subjects">
        <h2 className="text-base font-semibold">By subject</h2>
        {d.subjects.length ? (
          d.subjects.map((s) => <SubjectBlock key={s.id} subject={s} />)
        ) : (
          <EmptyState icon={<BarChart3 />} title="No subjects yet" action={<Button asChild size="sm"><Link to="/app/subjects">Add subjects</Link></Button>} />
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Learning history" icon={<History />} />
          <CardBody className="pt-3">
            {d.history.length ? (
              <ol className="space-y-3 border-l border-border pl-4">
                {d.history.map((h, i) => (
                  <li key={i} className="relative">
                    <span className="absolute -left-[21px] top-1.5 size-2 rounded-full bg-[var(--line-strong)]" />
                    <p className="text-sm">
                      {eventText(h.kind, h.detail)}
                      {h.topic_title && (
                        <>
                          {" · "}
                          {h.topic_id ? (
                            <Link to={`/app/topics/${h.topic_id}`} className="font-medium hover:underline">{h.topic_title}</Link>
                          ) : (
                            <span className="font-medium">{h.topic_title}</span>
                          )}
                        </>
                      )}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {h.subject_name ? `${h.subject_name} · ` : ""}
                      {timeAgo(h.created_at)}
                    </p>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-sm text-muted-foreground">Your learning activity will appear here as you study.</p>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Recent study sessions" description="Last 30 days" />
          <CardBody className="pt-3">
            {sessions.isPending ? (
              <Skeleton className="h-32" />
            ) : sessions.isError ? (
              <ErrorState error={sessions.error} onRetry={() => sessions.refetch()} />
            ) : sessions.data.length ? (
              <ul className="divide-y divide-border">
                {sessions.data.slice(0, 15).map((s) => (
                  <li key={s.id} className="flex items-center justify-between gap-3 py-2">
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{s.topic_title ?? "General study"}</span>
                      <span className="block truncate text-xs text-muted-foreground">
                        {s.subject_name ? `${s.subject_name} · ` : ""}
                        {s.kind} · {timeAgo(s.started_at)}
                      </span>
                    </span>
                    <span className="shrink-0 text-xs tabular-nums text-muted-foreground">{formatMinutes(Math.max(1, Math.round(s.duration_sec / 60)))}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No study sessions yet.</p>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}

function SubjectBlock({ subject }: { subject: ProgressData["subjects"][number] }) {
  const [open, setOpen] = useState(false);
  const p = subject.progress;
  return (
    <Card>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-5 py-4 text-left"
      >
        <span className="size-2.5 shrink-0 rounded-sm" style={{ background: subject.color || "var(--primary-base)" }} />
        <span className="min-w-0 flex-1 space-y-1.5">
          <span className="flex flex-wrap items-baseline justify-between gap-2">
            <span className="truncate text-sm font-semibold">{subject.name}</span>
            <span className="text-xs tabular-nums text-muted-foreground">
              {p.total ? `${p.covered}/${p.total} topics · ${p.completion_pct}%` : "No topics"} · {formatMinutes(subject.time_spent_min)} studied
            </span>
          </span>
          <ProgressBar value={p.completion_pct} label={`${subject.name} completion`} />
        </span>
        <ChevronDown className={cn("size-4 shrink-0 text-muted-foreground transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <div className="space-y-4 border-t border-border px-5 py-4">
          <StatusCounts counts={p.counts} />
          {subject.units.length === 0 && (
            <p className="text-sm text-muted-foreground">
              No units yet. <Link to={`/app/subjects/${subject.id}`} className="text-violet-ink underline">Add the syllabus</Link>.
            </p>
          )}
          {subject.units.map((u, ui) => (
            <div key={u.id} className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <Link to={`/app/units/${u.id}`} className="text-sm font-medium hover:underline">
                  Unit {ui + 1}: {u.title}
                </Link>
                <span className="text-xs tabular-nums text-muted-foreground">{u.progress.completion_pct}%</span>
              </div>
              {u.topics.length ? (
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full min-w-[640px] text-sm">
                    <thead className="bg-surface-2 text-left text-xs text-muted-foreground">
                      <tr>
                        <th scope="col" className="px-3 py-2 font-medium">Topic</th>
                        <th scope="col" className="px-3 py-2 font-medium">Status</th>
                        <th scope="col" className="px-3 py-2 font-medium">Time</th>
                        <th scope="col" className="px-3 py-2 font-medium">Doubts</th>
                        <th scope="col" className="px-3 py-2 font-medium">Revisions</th>
                        <th scope="col" className="px-3 py-2 font-medium">Practice</th>
                        <th scope="col" className="px-3 py-2 font-medium">Next revision</th>
                      </tr>
                    </thead>
                    <tbody>
                      {u.topics.map((t) => (
                        <tr key={t.id} className="border-t border-border align-top">
                          <td className="px-3 py-2">
                            <Link to={`/app/topics/${t.id}`} className="font-medium hover:underline">{t.title}</Link>
                            {t.status_reason && <p className="text-xs text-muted-foreground">{t.status_reason}</p>}
                          </td>
                          <td className="px-3 py-2"><StatusMenu topicId={t.id} status={t.status} /></td>
                          <td className="px-3 py-2 tabular-nums text-muted-foreground">
                            {t.time_spent_sec ? formatMinutes(Math.max(1, Math.round(t.time_spent_sec / 60))) : "–"}
                          </td>
                          <td className="px-3 py-2 tabular-nums text-muted-foreground">{t.doubts_asked || "–"}</td>
                          <td className="px-3 py-2 tabular-nums text-muted-foreground">{t.revisions_done || "–"}</td>
                          <td className="px-3 py-2 tabular-nums text-muted-foreground">
                            {t.assessment_total ? `${Math.round((100 * (t.assessment_correct ?? 0)) / t.assessment_total)}%` : "–"}
                          </td>
                          <td className="px-3 py-2 tabular-nums text-muted-foreground">{t.due_date ? shortDate(t.due_date) : "–"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">No topics in this unit.</p>
              )}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
