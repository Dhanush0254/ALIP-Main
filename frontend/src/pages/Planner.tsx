import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Info, Plus, RefreshCw, Settings2 } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router";

import { BudgetBar, KindTag, TaskList } from "@/components/planning/TaskList";
import { Button, IconButton } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ErrorState, Skeleton } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/Layout";
import { Modal } from "@/components/ui/Overlay";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toast";
import { Segmented } from "@/components/ui/Toggles";
import {
  errorMessage,
  get,
  localToday,
  post,
  type Candidate,
  type DayPlan,
  type SemesterDetail,
  type SubjectDetail,
  type TaskKind,
  type WeekDay,
} from "@/lib/api";
import { formatMinutes, invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn } from "@/lib/utils";

function shift(iso: string, days: number) {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function mondayOf(iso: string) {
  const d = new Date(`${iso}T00:00:00`);
  return shift(iso, -((d.getDay() + 6) % 7));
}
function label(iso: string, opts: Intl.DateTimeFormatOptions) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", opts);
}

export default function Planner() {
  const qc = useQueryClient();
  const today = localToday();
  const [date, setDate] = useState(today);
  const [adding, setAdding] = useState(false);
  const weekStart = mondayOf(date);

  const plan = useQuery({ queryKey: keys.plan(date), queryFn: () => get<DayPlan>("/planner", { date, today }) });
  const week = useQuery({ queryKey: keys.week(weekStart), queryFn: () => get<WeekDay[]>("/planner/week", { start: weekStart, today }) });

  const regen = useMutation({
    mutationFn: () => post<DayPlan>("/planner/regenerate", undefined, { date, today }),
    onSuccess: () => {
      invalidateLearning(qc);
      toast.success("Plan updated", { description: "Completed and skipped tasks were kept." });
    },
    onError: (e) => toast.error("Couldn't re-plan", { description: errorMessage(e) }),
  });

  const isPast = date < today;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Study planner"
        description="A realistic plan for each day, built from your exams, progress and revision schedule."
        actions={
          <Button asChild variant="secondary" size="sm">
            <Link to="/app/settings">
              <Settings2 /> Study availability
            </Link>
          </Button>
        }
      />

      <Card>
        <CardBody className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1">
              <IconButton label="Previous day" size="icon-sm" onClick={() => setDate(shift(date, -1))}>
                <ChevronLeft />
              </IconButton>
              <h2 className="min-w-[11rem] text-center text-sm font-semibold">
                {date === today ? "Today, " : date === shift(today, 1) ? "Tomorrow, " : ""}
                {label(date, { weekday: "long", day: "numeric", month: "short" })}
              </h2>
              <IconButton label="Next day" size="icon-sm" onClick={() => setDate(shift(date, 1))}>
                <ChevronRight />
              </IconButton>
            </div>
            <div className="flex items-center gap-2">
              {date !== today && (
                <Button size="sm" variant="ghost" onClick={() => setDate(today)}>
                  Today
                </Button>
              )}
              <Input type="date" aria-label="Go to date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} wrapperClassName="w-40" />
            </div>
          </div>
          <WeekStrip days={week.data} loading={week.isPending} selected={date} today={today} onSelect={setDate} />
        </CardBody>
      </Card>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <Card className="min-w-0">
          <CardHeader
            title={isPast ? "What was planned" : "Plan for this day"}
            description={plan.data && plan.data.budget_minutes > 0 ? `${formatMinutes(plan.data.budget_minutes)} of study time available` : undefined}
            action={
              <div className="flex gap-1">
                {!isPast && (
                  <Button size="sm" variant="ghost" onClick={() => setAdding(true)}>
                    <Plus /> Add topic
                  </Button>
                )}
                <Button size="sm" variant="secondary" onClick={() => regen.mutate()} loading={regen.isPending} disabled={isPast}
                  title={isPast ? "Past days can't be re-planned" : "Rebuild pending tasks from your latest progress"}>
                  {!regen.isPending && <RefreshCw />} Re-plan
                </Button>
              </div>
            }
          />
          <CardBody className="space-y-4">
            {plan.isPending ? (
              <div className="space-y-2">
                <Skeleton className="h-4 w-2/3" />
                <Skeleton className="h-20" />
                <Skeleton className="h-20" />
              </div>
            ) : plan.isError ? (
              <ErrorState error={plan.error} onRetry={() => plan.refetch()} />
            ) : (
              <>
                {plan.data.budget_minutes > 0 && plan.data.tasks.length > 0 && (
                  <BudgetBar budget={plan.data.budget_minutes} planned={plan.data.planned_minutes} done={plan.data.done_minutes} studied={plan.data.studied_minutes} />
                )}
                {plan.data.tasks.length ? (
                  <TaskList tasks={plan.data.tasks} readOnly={isPast} />
                ) : (
                  <div className="space-y-2 rounded-lg bg-surface-2 px-4 py-8 text-center">
                    <p className="text-sm text-muted-foreground">{plan.data.message ?? (isPast ? "Nothing was planned for this day." : "Nothing planned yet.")}</p>
                    {plan.data.message?.includes("semester") && (
                      <Button asChild size="sm"><Link to="/app/setup">Set up semester</Link></Button>
                    )}
                    {plan.data.message?.includes("syllabus") && (
                      <Button asChild size="sm"><Link to="/app/subjects">Add syllabus</Link></Button>
                    )}
                    {plan.data.message?.includes("No study time") && (
                      <Button asChild size="sm" variant="secondary"><Link to="/app/settings">Change availability</Link></Button>
                    )}
                  </div>
                )}
              </>
            )}
          </CardBody>
        </Card>

        <Card className="h-fit">
          <CardHeader title="How this plan is built" icon={<Info />} />
          <CardBody className="space-y-3 pt-3 text-sm text-muted-foreground">
            <ol className="list-decimal space-y-1.5 pl-4">
              <li>Topics you marked <strong className="text-foreground">confusing</strong> come first.</li>
              <li>Then topics whose <strong className="text-foreground">revision is due</strong> or with a weak practice score.</li>
              <li>Then topics you <strong className="text-foreground">started</strong> but haven't finished.</li>
              <li>Then the <strong className="text-foreground">next topics</strong> in syllabus order.</li>
            </ol>
            <p>Subjects with an exam in the next 45 days get a boost that grows as the exam gets closer. Topics you skipped recently are pushed back a little.</p>
            <p>Tasks are added until your study time for the day is used, with at most two per subject and your maximum tasks per day. Completed and skipped tasks are kept when you re-plan.</p>
          </CardBody>
        </Card>
      </div>

      <AddTopicModal open={adding} onOpenChange={setAdding} date={date} />
    </div>
  );
}

function WeekStrip({
  days,
  loading,
  selected,
  today,
  onSelect,
}: {
  days?: WeekDay[];
  loading: boolean;
  selected: string;
  today: string;
  onSelect: (d: string) => void;
}) {
  if (loading || !days) return <Skeleton className="h-16" />;
  return (
    <div className="grid grid-cols-7 gap-1" role="group" aria-label="This week">
      {days.map((d) => {
        const active = d.date === selected;
        return (
          <button
            key={d.date}
            type="button"
            onClick={() => onSelect(d.date)}
            aria-pressed={active}
            aria-label={`${label(d.date, { weekday: "long", day: "numeric", month: "short" })}: ${d.tasks} tasks, ${d.done} done, ${d.budget_minutes} minutes available`}
            className={cn(
              "flex min-w-0 flex-col items-center gap-0.5 rounded-lg border px-1 py-2 text-center transition-colors",
              active ? "border-primary bg-primary-soft" : "border-border hover:bg-muted",
            )}
          >
            <span className={cn("text-[11px] font-medium", d.date === today ? "text-violet-ink" : "text-muted-foreground")}>
              {label(d.date, { weekday: "short" })}
            </span>
            <span className="text-sm font-semibold tabular-nums">{label(d.date, { day: "numeric" })}</span>
            <span className="text-[10.5px] tabular-nums text-muted-foreground">
              {d.budget_minutes === 0 ? "Rest" : d.tasks ? `${d.done}/${d.tasks}` : "–"}
            </span>
          </button>
        );
      })}
    </div>
  );
}

const KIND_OPTIONS: { value: TaskKind; label: string }[] = [
  { value: "learn", label: "Learn" },
  { value: "continue", label: "Continue" },
  { value: "revise", label: "Revise" },
  { value: "practice", label: "Practise" },
];

function AddTopicModal({ open, onOpenChange, date }: { open: boolean; onOpenChange: (o: boolean) => void; date: string }) {
  const qc = useQueryClient();
  const [mode, setMode] = useState<"suggested" | "browse">("suggested");
  const [subjectId, setSubjectId] = useState<string>();
  const [topicId, setTopicId] = useState<string>();
  const [kind, setKind] = useState<TaskKind>("learn");
  const [minutes, setMinutes] = useState("30");

  const suggestions = useQuery({
    queryKey: keys.suggestions,
    queryFn: () => get<Candidate[]>("/planner/suggestions", { today: localToday(), limit: 15 }),
    enabled: open,
  });
  const semester = useQuery({ queryKey: keys.currentSemester, queryFn: () => get<SemesterDetail | null>("/semesters/current"), enabled: open && mode === "browse" });
  const subject = useQuery({
    queryKey: keys.subject(Number(subjectId)),
    queryFn: () => get<SubjectDetail>(`/subjects/${subjectId}`),
    enabled: open && !!subjectId,
  });
  const topicOptions = useMemo(
    () =>
      (subject.data?.units ?? []).flatMap((u, i) =>
        u.topics.map((t) => ({ value: String(t.id), label: `Unit ${i + 1} · ${t.title}` })),
      ),
    [subject.data],
  );

  const add = useMutation({
    mutationFn: (v: { topic_id: number; kind: TaskKind; est_minutes: number }) =>
      post("/planner/tasks", { ...v, scheduled_date: date }, { today: localToday() }),
    onSuccess: () => {
      invalidateLearning(qc);
      toast.success("Added to the plan");
      onOpenChange(false);
      setTopicId(undefined);
    },
    onError: (e) => toast.error("Couldn't add the topic", { description: errorMessage(e) }),
  });

  const mins = Number(minutes);
  const minsOk = mins >= 5 && mins <= 480;

  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title="Add a topic to this day"
      description={label(date, { weekday: "long", day: "numeric", month: "long" })}
      className="max-w-xl"
      footer={
        mode === "browse" ? (
          <>
            <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button disabled={!topicId || !minsOk} loading={add.isPending}
              onClick={() => topicId && add.mutate({ topic_id: Number(topicId), kind, est_minutes: mins })}>
              Add
            </Button>
          </>
        ) : undefined
      }
    >
      <div className="space-y-4">
        <Segmented
          label="How to choose"
          value={mode}
          onChange={setMode}
          options={[
            { value: "suggested", label: "Suggested" },
            { value: "browse", label: "Browse subjects" },
          ]}
        />
        {mode === "suggested" ? (
          suggestions.isPending ? (
            <Skeleton className="h-32" />
          ) : suggestions.isError ? (
            <ErrorState error={suggestions.error} onRetry={() => suggestions.refetch()} />
          ) : !suggestions.data.length ? (
            <p className="text-sm text-muted-foreground">No suggestions right now. Use “Browse subjects” to pick any topic.</p>
          ) : (
            <ul className="divide-y divide-border rounded-lg border border-border">
              {suggestions.data.map((c) => (
                <li key={c.topic_id} className="flex items-center gap-3 px-3 py-2.5">
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <KindTag kind={c.kind} />
                      <span className="text-sm font-medium">{c.topic_title}</span>
                    </div>
                    <p className="text-xs text-muted-foreground">{c.subject_name} · {formatMinutes(c.est_minutes)}</p>
                    <p className="text-xs text-foreground/80">{c.reasons.join(" · ")}</p>
                  </div>
                  <Button size="sm" variant="soft" disabled={add.isPending}
                    onClick={() => add.mutate({ topic_id: c.topic_id, kind: c.kind === "clarify" ? "revise" : c.kind, est_minutes: c.est_minutes })}>
                    <Plus /> Add
                  </Button>
                </li>
              ))}
            </ul>
          )
        ) : (
          <div className="space-y-3">
            <div className="space-y-1.5">
              <span className="text-sm font-medium">Subject</span>
              <Select aria-label="Subject" value={subjectId} placeholder={semester.isPending ? "Loading…" : "Choose a subject"}
                onValueChange={(v) => { setSubjectId(v); setTopicId(undefined); }}
                options={(semester.data?.subjects ?? []).map((s) => ({ value: String(s.id), label: s.name }))} />
            </div>
            <div className="space-y-1.5">
              <span className="text-sm font-medium">Topic</span>
              <Select aria-label="Topic" value={topicId} disabled={!subjectId || subject.isPending}
                placeholder={!subjectId ? "Choose a subject first" : topicOptions.length ? "Choose a topic" : "This subject has no topics yet"}
                onValueChange={setTopicId} options={topicOptions} />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <span className="text-sm font-medium">Task</span>
                <Select aria-label="Task type" value={kind} onValueChange={(v) => setKind(v as TaskKind)} options={KIND_OPTIONS} />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="add-min" className="text-sm font-medium">Minutes</label>
                <Input id="add-min" type="number" min={5} max={480} value={minutes} onChange={(e) => setMinutes(e.target.value)} aria-invalid={!minsOk || undefined} />
              </div>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
