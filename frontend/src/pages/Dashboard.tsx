import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, BookOpen, CalendarDays, Clock, GraduationCap, Plus, RotateCcw } from "lucide-react";
import { Link } from "react-router";

import { BudgetBar, KindTag, TaskList } from "@/components/planning/TaskList";
import { StatusCounts } from "@/components/planning/StatusCounts";
import { StatusBadge } from "@/components/study/Status";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, ProgressBar, Skeleton } from "@/components/ui/Feedback";
import { toast } from "@/components/ui/Toast";
import { errorMessage, get, localToday, post, type Candidate, type Dashboard as DashboardData, type StudyTask } from "@/lib/api";
import { daysLabel, formatMinutes, invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn, timeAgo } from "@/lib/utils";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function Dashboard() {
  const today = localToday();
  const q = useQuery({ queryKey: keys.dashboard, queryFn: () => get<DashboardData>("/dashboard", { today }) });

  if (q.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-64" />
        <div className="grid gap-4 md:grid-cols-2">
          <Skeleton className="h-40" />
          <Skeleton className="h-40" />
        </div>
      </div>
    );
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  const d = q.data;

  if (!d.semester)
    return (
      <div className="mx-auto max-w-xl py-10">
        <EmptyState
          icon={<GraduationCap />}
          title={`Welcome, ${d.name}`}
          description="ALIP plans your studies around your semester. Start by adding your semester, timetable and subjects — it takes a few minutes, and you can edit everything later."
          action={
            <Button asChild>
              <Link to="/app/setup">
                Set up my semester <ArrowRight />
              </Link>
            </Button>
          }
        />
      </div>
    );

  const plan = d.plan!;
  const dateLabel = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  const pending = plan.tasks.filter((t) => t.status === "pending" || t.status === "in_progress").length;

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <p className="text-sm text-muted-foreground">
          {dateLabel} · {d.semester.name}
        </p>
        <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">
          {greeting()}, {d.name}
        </h1>
        <p className="text-sm text-muted-foreground">
          {plan.tasks.length === 0
            ? plan.message ?? "Nothing planned for today."
            : pending === 0
              ? "You've finished today's plan. Well done."
              : `${pending} study task${pending > 1 ? "s" : ""} planned for today.`}
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader
              title="Today's plan"
              description="Chosen from your exams, progress and revision schedule"
              action={
                <Button asChild variant="ghost" size="sm">
                  <Link to="/app/planner">
                    Planner <ArrowRight />
                  </Link>
                </Button>
              }
            />
            <CardBody className="space-y-4">
              {plan.budget_minutes > 0 && (
                <BudgetBar budget={plan.budget_minutes} planned={plan.planned_minutes} done={plan.done_minutes} studied={plan.studied_minutes} />
              )}
              {plan.tasks.length ? (
                <TaskList tasks={plan.tasks} />
              ) : (
                <p className="rounded-lg bg-surface-2 px-4 py-6 text-center text-sm text-muted-foreground">{plan.message}</p>
              )}
            </CardBody>
          </Card>

          <Priorities items={d.priorities ?? []} planned={plan.tasks} />
          <Overview data={d} />
        </div>

        <aside className="min-w-0 space-y-6">
          <Exams data={d} />
          <Classes data={d} />
          <Card>
            <CardBody className="space-y-3">
              <Link to="/app/revision" className="flex items-center justify-between gap-3 rounded-lg hover:opacity-80">
                <span className="flex items-center gap-2 text-sm font-medium">
                  <RotateCcw className="size-4 text-amber" /> Revision
                </span>
                <span className="text-sm text-muted-foreground">
                  {d.revision_due ? `${d.revision_due} topic${d.revision_due > 1 ? "s" : ""} need attention` : "Nothing due"}
                </span>
              </Link>
              <div className="flex items-center justify-between gap-3 text-sm">
                <span className="flex items-center gap-2 font-medium">
                  <Clock className="size-4 text-muted-foreground" /> Last 7 days
                </span>
                <span className="text-muted-foreground">{formatMinutes(d.week_study_minutes ?? 0)} studied</span>
              </div>
            </CardBody>
          </Card>
          {!!d.continue?.length && (
            <Card>
              <CardHeader title="Continue where you left off" />
              <CardBody className="pt-3">
                <ul className="space-y-1">
                  {d.continue.map((c) => (
                    <li key={c.id}>
                      <Link to={`/app/topics/${c.id}`} className="flex items-center justify-between gap-2 rounded-lg px-2 py-2 hover:bg-muted">
                        <span className="min-w-0">
                          <span className="block truncate text-sm font-medium">{c.title}</span>
                          <span className="block truncate text-xs text-muted-foreground">
                            {c.subject_name} · {timeAgo(c.last_opened_at)}
                          </span>
                        </span>
                        <StatusBadge status={c.status} />
                      </Link>
                    </li>
                  ))}
                </ul>
              </CardBody>
            </Card>
          )}
        </aside>
      </div>
    </div>
  );
}

function Priorities({ items, planned }: { items: Candidate[]; planned: StudyTask[] }) {
  const qc = useQueryClient();
  const plannedTopics = new Set(planned.filter((t) => t.status !== "skipped").map((t) => t.topic_id));
  const add = useMutation({
    mutationFn: (c: Candidate) =>
      post("/planner/tasks", { topic_id: c.topic_id, scheduled_date: localToday(), kind: c.kind, est_minutes: c.est_minutes }, { today: localToday() }),
    onSuccess: () => {
      invalidateLearning(qc);
      toast.success("Added to today's plan");
    },
    onError: (e) => toast.error("Couldn't add it", { description: errorMessage(e) }),
  });
  if (!items.length) return null;
  return (
    <Card>
      <CardHeader title="Priority recommendations" description="What needs your attention most, and why" />
      <CardBody className="pt-3">
        <ul className="divide-y divide-border">
          {items.map((c) => (
            <li key={c.topic_id} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-center">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <KindTag kind={c.kind} />
                  <Link to={`/app/topics/${c.topic_id}`} className="text-sm font-medium hover:underline">
                    {c.topic_title}
                  </Link>
                </div>
                <p className="text-xs text-muted-foreground">
                  {c.subject_name} · {c.unit_title}
                </p>
                <p className="text-xs text-foreground/80">{c.reasons.join(" · ")}</p>
              </div>
              <div className="flex shrink-0 gap-1">
                <Button asChild size="sm" variant="secondary">
                  <Link to={`/app/topics/${c.topic_id}`}>Open</Link>
                </Button>
                {!plannedTopics.has(c.topic_id) && (
                  <Button size="sm" variant="soft" onClick={() => add.mutate(c)} disabled={add.isPending}>
                    <Plus /> Today
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  );
}

function Overview({ data }: { data: DashboardData }) {
  const o = data.overview!;
  return (
    <Card>
      <CardHeader
        title="Academic overview"
        description={o.total ? `${o.covered} of ${o.total} topics covered this semester` : "Add syllabus topics to track coverage"}
        action={
          <Button asChild variant="ghost" size="sm">
            <Link to="/app/progress">
              Progress <ArrowRight />
            </Link>
          </Button>
        }
      />
      <CardBody className="space-y-5">
        {o.total > 0 && (
          <div className="space-y-2">
            <div className="flex items-baseline justify-between">
              <span className="text-sm font-medium">Syllabus completion</span>
              <span className="text-sm tabular-nums text-muted-foreground">{o.completion_pct}%</span>
            </div>
            <ProgressBar value={o.completion_pct} label="Syllabus completion" />
            <StatusCounts counts={o.counts} />
          </div>
        )}
        {data.subjects?.length ? (
          <ul className="space-y-3">
            {data.subjects.map((s) => (
              <li key={s.id}>
                <Link to={`/app/subjects/${s.id}`} className="block space-y-1.5 rounded-lg p-1 hover:bg-muted">
                  <div className="flex items-center justify-between gap-2 text-sm">
                    <span className="flex min-w-0 items-center gap-2">
                      <span className="size-2.5 shrink-0 rounded-sm" style={{ background: s.color || "var(--primary-base)" }} />
                      <span className="truncate font-medium">{s.name}</span>
                    </span>
                    <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
                      {s.progress.total ? `${s.progress.covered}/${s.progress.total} · ${s.progress.completion_pct}%` : "No topics yet"}
                    </span>
                  </div>
                  <ProgressBar value={s.progress.completion_pct} label={`${s.name} completion`} />
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            No subjects yet. <Link className="text-violet-ink underline" to="/app/subjects">Add subjects</Link>.
          </p>
        )}
      </CardBody>
    </Card>
  );
}

function Exams({ data }: { data: DashboardData }) {
  return (
    <Card>
      <CardHeader title="Upcoming exams" icon={<CalendarDays />} />
      <CardBody className="pt-3">
        {data.exams?.length ? (
          <ul className="space-y-2">
            {data.exams.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-3">
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{e.title}</span>
                  <span className="block truncate text-xs text-muted-foreground">
                    {e.subject_name ?? "All subjects"} · {new Date(`${e.exam_date}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}
                  </span>
                </span>
                <span className={cn("shrink-0 text-xs font-medium tabular-nums", e.days_left <= 7 ? "text-danger" : "text-muted-foreground")}>
                  {daysLabel(e.days_left)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            No exam dates yet. <Link to="/app/semester" className="text-violet-ink underline">Add them</Link> so plans can prioritise.
          </p>
        )}
      </CardBody>
    </Card>
  );
}

function Classes({ data }: { data: DashboardData }) {
  const classes = (data.classes_today ?? []).filter((c) => c.kind !== "break");
  return (
    <Card>
      <CardHeader title="Today's classes" icon={<BookOpen />} />
      <CardBody className="pt-3">
        {classes.length ? (
          <ul className="space-y-2">
            {classes.map((c, i) => (
              <li key={i} className="flex items-center gap-3 text-sm">
                <span className="w-24 shrink-0 tabular-nums text-xs text-muted-foreground">
                  {c.start_time}–{c.end_time}
                </span>
                <span className="size-2 shrink-0 rounded-sm" style={{ background: c.color || "var(--line-strong)" }} />
                {c.subject_id ? (
                  <Link to={`/app/subjects/${c.subject_id}`} className="min-w-0 truncate hover:underline">
                    {c.subject_name ?? c.label}
                  </Link>
                ) : (
                  <span className="min-w-0 truncate">{c.label}</span>
                )}
                {c.kind === "lab" && <span className="text-xs text-muted-foreground">Lab</span>}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">No classes in your timetable today.</p>
        )}
      </CardBody>
    </Card>
  );
}
