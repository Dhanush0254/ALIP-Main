import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  CalendarClock,
  Check,
  Clock,
  HelpCircle,
  MoreHorizontal,
  Play,
  RotateCcw,
  SkipForward,
  Sparkles,
  Timer,
  Trash2,
  Undo2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import { StatusBadge } from "@/components/study/Status";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Overlay";
import { Menu, type MenuItem } from "@/components/ui/Popups";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, localToday, patch, type StudyTask, type TaskKind } from "@/lib/api";
import { formatMinutes, invalidateLearning } from "@/lib/hooks";
import { cn } from "@/lib/utils";

export const KIND_META: Record<TaskKind, { label: string; icon: ReactNode; className: string }> = {
  learn: { label: "Learn", icon: <Sparkles />, className: "bg-primary-soft text-violet-ink" },
  continue: { label: "Continue", icon: <Play />, className: "bg-primary-soft text-violet-ink" },
  revise: { label: "Revise", icon: <RotateCcw />, className: "bg-amber-soft text-amber" },
  clarify: { label: "Clarify", icon: <HelpCircle />, className: "bg-danger/10 text-danger" },
  practice: { label: "Practise", icon: <Timer />, className: "bg-teal-soft text-teal" },
};

export function KindTag({ kind }: { kind: TaskKind }) {
  const m = KIND_META[kind];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium [&_svg]:size-3", m.className)}>
      {m.icon}
      {m.label}
    </span>
  );
}

function prettyDate(iso: string) {
  const d = new Date(`${iso}T00:00:00`);
  return d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
}

/** A day's study tasks with start / done / skip / undo / reschedule / minutes / delete. */
export function TaskList({
  tasks,
  readOnly = false,
  compact = false,
}: {
  tasks: StudyTask[];
  readOnly?: boolean;
  compact?: boolean;
}) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const today = localToday();
  const [moving, setMoving] = useState<StudyTask | null>(null);
  const [moveDate, setMoveDate] = useState("");
  const [timing, setTiming] = useState<StudyTask | null>(null);
  const [minutes, setMinutes] = useState("");

  const update = useMutation({
    mutationFn: (v: { id: number; body: Record<string, unknown> }) => patch<StudyTask>(`/planner/tasks/${v.id}`, v.body, { today }),
    onSuccess: (t, v) => {
      invalidateLearning(qc);
      if (v.body.scheduled_date) toast.success(`Moved to ${prettyDate(String(v.body.scheduled_date))}`);
      else if (v.body.status === "done") toast.success("Task completed", { description: t.title });
      else if (v.body.status === "skipped") toast("Task skipped", { description: "It will be suggested again later." });
    },
    onError: (e) => toast.error("Couldn't update the task", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/planner/tasks/${id}`),
    onSuccess: () => {
      invalidateLearning(qc);
      toast.success("Task removed");
    },
    onError: (e) => toast.error("Couldn't remove the task", { description: errorMessage(e) }),
  });

  const set = (t: StudyTask, body: Record<string, unknown>) => update.mutate({ id: t.id, body });

  function start(t: StudyTask) {
    if (!t.topic_id) return;
    update.mutate(
      { id: t.id, body: { status: "in_progress" } },
      { onSuccess: () => navigate(`/app/topics/${t.topic_id}?task=${t.id}`) },
    );
  }

  return (
    <>
      <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
        {tasks.map((t) => {
          const finished = t.status === "done" || t.status === "skipped";
          const menu: (MenuItem | "separator")[] = [];
          if (!readOnly) {
            if (!finished) {
              menu.push({ label: "Move to tomorrow", icon: <CalendarClock />, onSelect: () => set(t, { scheduled_date: localToday(1) }) });
              menu.push({
                label: "Pick another day…",
                icon: <CalendarClock />,
                onSelect: () => {
                  setMoving(t);
                  setMoveDate(localToday(1));
                },
              });
              menu.push({
                label: "Change time…",
                icon: <Clock />,
                onSelect: () => {
                  setTiming(t);
                  setMinutes(String(t.est_minutes));
                },
              });
              menu.push({ label: "Skip", icon: <SkipForward />, onSelect: () => set(t, { status: "skipped" }) });
            } else {
              menu.push({ label: "Undo", icon: <Undo2 />, onSelect: () => set(t, { status: "pending" }) });
            }
            if (t.manual) {
              menu.push("separator");
              menu.push({ label: "Remove", icon: <Trash2 />, danger: true, onSelect: () => remove.mutate(t.id) });
            }
          }
          return (
            <li key={t.id} className={cn("flex gap-3 px-4 py-3", finished && "bg-surface-2/60")}>
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <KindTag kind={t.kind} />
                  {t.topic_id ? (
                    <Link
                      to={`/app/topics/${t.topic_id}`}
                      className={cn("text-sm font-medium hover:underline", finished && "text-muted-foreground line-through")}
                    >
                      {t.topic_title ?? t.title}
                    </Link>
                  ) : (
                    <span className="text-sm font-medium">{t.title}</span>
                  )}
                  {t.status === "done" && <Badge tone="success"><Check /> Done</Badge>}
                  {t.status === "skipped" && <Badge>Skipped</Badge>}
                  {t.status === "in_progress" && <Badge tone="violet">In progress</Badge>}
                </div>
                <p className="text-xs text-muted-foreground">
                  {[t.subject_name, t.unit_title].filter(Boolean).join(" · ")}
                  {` · ${formatMinutes(t.est_minutes)}`}
                  {t.original_date && t.original_date !== t.scheduled_date && ` · moved from ${prettyDate(t.original_date)}`}
                </p>
                {!compact && t.reason && <p className="text-xs text-foreground/80">Why: {t.reason}</p>}
                {compact && t.reason && <p className="line-clamp-1 text-xs text-foreground/80">{t.reason}</p>}
                {!compact && t.topic_status && <StatusBadge status={t.topic_status} />}
              </div>
              {!readOnly && (
                <div className="flex shrink-0 items-start gap-1">
                  {!finished && t.topic_id && (
                    <Button size="sm" onClick={() => start(t)} disabled={update.isPending} aria-label={`Start ${t.title}`}>
                      <Play /> <span className="hidden sm:inline">Start</span>
                    </Button>
                  )}
                  {!finished && (
                    <Button size="sm" variant="secondary" onClick={() => set(t, { status: "done" })} disabled={update.isPending} aria-label={`Mark ${t.title} done`}>
                      <Check /> <span className="hidden sm:inline">Done</span>
                    </Button>
                  )}
                  {menu.length > 0 && (
                    <Menu
                      trigger={
                        <button type="button" aria-label={`More actions for ${t.title}`} className="grid size-8 place-items-center rounded-md text-muted-foreground hover:bg-muted">
                          <MoreHorizontal className="size-4" />
                        </button>
                      }
                      items={menu}
                    />
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>

      <Modal
        open={!!moving}
        onOpenChange={(o) => !o && setMoving(null)}
        title="Reschedule task"
        description={moving?.title}
        footer={
          <>
            <Button variant="ghost" onClick={() => setMoving(null)}>Cancel</Button>
            <Button
              disabled={!moveDate || moveDate < today}
              loading={update.isPending}
              onClick={() => moving && update.mutate({ id: moving.id, body: { scheduled_date: moveDate } }, { onSuccess: () => setMoving(null) })}
            >
              Move
            </Button>
          </>
        }
      >
        <label className="mb-1.5 block text-sm font-medium" htmlFor="move-date">New date</label>
        <Input id="move-date" type="date" min={today} value={moveDate} onChange={(e) => setMoveDate(e.target.value)} />
      </Modal>

      <Modal
        open={!!timing}
        onOpenChange={(o) => !o && setTiming(null)}
        title="Change planned time"
        description={timing?.title}
        footer={
          <>
            <Button variant="ghost" onClick={() => setTiming(null)}>Cancel</Button>
            <Button
              disabled={!(Number(minutes) >= 5 && Number(minutes) <= 480)}
              loading={update.isPending}
              onClick={() => timing && update.mutate({ id: timing.id, body: { est_minutes: Number(minutes) } }, { onSuccess: () => setTiming(null) })}
            >
              Save
            </Button>
          </>
        }
      >
        <label className="mb-1.5 block text-sm font-medium" htmlFor="task-min">Minutes (5–480)</label>
        <Input id="task-min" type="number" min={5} max={480} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
      </Modal>
    </>
  );
}

/** Planned vs available vs actually studied minutes for a day. */
export function BudgetBar({ budget, planned, done, studied }: { budget: number; planned: number; done: number; studied: number }) {
  const max = Math.max(budget, planned, 1);
  return (
    <div className="space-y-1.5">
      <div className="relative h-2 overflow-hidden rounded-full bg-muted" role="img" aria-label={`${done} of ${planned} planned minutes done; ${budget} minutes available`}>
        <div className="absolute inset-y-0 left-0 rounded-full bg-primary/30" style={{ width: `${(100 * planned) / max}%` }} />
        <div className="absolute inset-y-0 left-0 rounded-full bg-primary" style={{ width: `${(100 * done) / max}%` }} />
      </div>
      <p className="text-xs text-muted-foreground">
        {formatMinutes(done)} done of {formatMinutes(planned)} planned · {formatMinutes(budget)} available · {formatMinutes(studied)} studied today
      </p>
    </div>
  );
}
