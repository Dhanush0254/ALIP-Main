import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  CalendarDays,
  CalendarPlus,
  CheckCircle2,
  FileUp,
  MoreHorizontal,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { EntryDialog, ExamDialog, SemesterDialog } from "@/components/semester/dialogs";
import { daysUntil, examKindLabel, formatDay } from "@/components/semester/fields";
import { todayDayIndex, WeekGrid } from "@/components/semester/WeekGrid";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody } from "@/components/ui/Card";
import { EmptyState, ErrorState, ProgressBar, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { TabPanel, Tabs } from "@/components/ui/Navigation";
import { ConfirmModal } from "@/components/ui/Overlay";
import { Menu } from "@/components/ui/Popups";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, get, post, type Exam, type Semester as SemesterT, type SemesterDetail, type TimetableEntry } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn } from "@/lib/utils";

export default function Semester() {
  const [tab, setTab] = useState("timetable");
  const [editSem, setEditSem] = useState<SemesterT | null>(null);
  const [semDialog, setSemDialog] = useState(false);
  const current = useQuery({ queryKey: keys.currentSemester, queryFn: () => get<SemesterDetail | null>("/semesters/current") });

  const openNew = () => {
    setEditSem(null);
    setSemDialog(true);
  };

  if (current.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-16" />
        <Skeleton className="h-72" />
      </div>
    );
  if (current.isError) return <ErrorState error={current.error} onRetry={() => current.refetch()} />;

  const sem = current.data;
  if (!sem)
    return (
      <>
        <PageHeader title="My Semester" description="Your timetable, exam dates and semesters live here." />
        <EmptyState
          icon={<CalendarDays />}
          title="No current semester"
          description="Set up your semester to add your timetable, subjects and exam dates."
          action={
            <>
              <Button asChild>
                <Link to="/app/setup">Start semester setup</Link>
              </Button>
              <Button variant="secondary" onClick={openNew}>Just create a semester</Button>
            </>
          }
        />
        <div className="mt-8">
          <SemestersList onEdit={(s) => { setEditSem(s); setSemDialog(true); }} onNew={openNew} />
        </div>
        <SemesterDialog open={semDialog} onOpenChange={setSemDialog} semester={editSem} />
      </>
    );

  const range = sem.start_date || sem.end_date ? `${formatDay(sem.start_date)} – ${formatDay(sem.end_date)}` : "Dates not set";

  return (
    <>
      <PageHeader
        eyebrow={[sem.academic_year, sem.number ? `Semester ${sem.number}` : null].filter(Boolean).join(" · ") || "Current semester"}
        title={sem.name}
        description={range}
        actions={
          <Button variant="secondary" size="sm" onClick={() => { setEditSem(sem); setSemDialog(true); }}>
            <Pencil /> Edit details
          </Button>
        }
      />

      <Card className="mb-6">
        <CardBody className="grid gap-4 sm:grid-cols-4">
          <Stat label="Subjects" value={sem.subjects.length} />
          <Stat label="Weekly class slots" value={sem.timetable.filter((e) => e.kind !== "break").length} />
          <Stat label="Upcoming exams" value={sem.exams.filter((e) => daysUntil(e.exam_date) >= 0).length} />
          <div className="space-y-1.5">
            <div className="text-xs text-muted-foreground">Syllabus covered</div>
            <div className="text-lg font-semibold tabular-nums">
              {sem.progress.total ? `${sem.progress.completion_pct}%` : "—"}
            </div>
            <ProgressBar value={sem.progress.completion_pct} label="Syllabus covered" />
            <p className="text-[11px] text-muted-foreground">
              {sem.progress.total ? `${sem.progress.covered} of ${sem.progress.total} topics` : "Add syllabi to track coverage"}
            </p>
          </div>
        </CardBody>
      </Card>

      <Tabs
        value={tab}
        onValueChange={setTab}
        tabs={[
          { value: "timetable", label: "Timetable" },
          { value: "exams", label: "Exams", count: sem.exams.length },
          { value: "semesters", label: "All semesters" },
        ]}
      >
        <TabPanel value="timetable">
          <TimetableTab semester={sem} />
        </TabPanel>
        <TabPanel value="exams">
          <ExamsTab semester={sem} />
        </TabPanel>
        <TabPanel value="semesters">
          <SemestersList onEdit={(s) => { setEditSem(s); setSemDialog(true); }} onNew={openNew} />
        </TabPanel>
      </Tabs>
      <SemesterDialog open={semDialog} onOpenChange={setSemDialog} semester={editSem} />
    </>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="space-y-1">
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="text-lg font-semibold tabular-nums">{value}</div>
    </div>
  );
}

/* ---------------------------------------------------------- timetable -- */

function TimetableTab({ semester }: { semester: SemesterDetail }) {
  const [open, setOpen] = useState(false);
  const [entry, setEntry] = useState<TimetableEntry | null>(null);
  const has = semester.timetable.length > 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          {has ? "Click a class to edit or delete it." : "Your weekly timetable is empty."}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" asChild>
            <Link to="/app/semester/timetable/import">
              <FileUp /> {has ? "Re-import timetable" : "Import timetable"}
            </Link>
          </Button>
          <Button size="sm" onClick={() => { setEntry(null); setOpen(true); }}>
            <Plus /> Add class
          </Button>
        </div>
      </div>
      {has ? (
        <Card>
          <CardBody>
            <WeekGrid entries={semester.timetable} todayIndex={todayDayIndex()} onEdit={(e) => { setEntry(e); setOpen(true); }} />
          </CardBody>
        </Card>
      ) : (
        <EmptyState
          icon={<CalendarDays />}
          title="No classes yet"
          description="Upload your college timetable (PDF, Word or a photo) and review what was read, or add classes one by one."
          action={
            <Button asChild>
              <Link to="/app/semester/timetable/import">
                <FileUp /> Import timetable
              </Link>
            </Button>
          }
        />
      )}
      <EntryDialog open={open} onOpenChange={setOpen} semesterId={semester.id} subjects={semester.subjects} entry={entry} defaultDay={todayDayIndex() > 5 ? 0 : todayDayIndex()} />
    </div>
  );
}

/* -------------------------------------------------------------- exams -- */

function ExamsTab({ semester }: { semester: SemesterDetail }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [exam, setExam] = useState<Exam | null>(null);
  const [deleting, setDeleting] = useState<Exam | null>(null);
  const remove = useMutation({
    mutationFn: (id: number) => del(`/exams/${id}`),
    onSuccess: () => {
      toast.success("Exam removed");
      invalidateLearning(qc);
    },
    onError: (e) => toast.error("Couldn't remove the exam", { description: errorMessage(e) }),
  });

  const upcoming = semester.exams.filter((e) => daysUntil(e.exam_date) >= 0);
  const past = semester.exams.filter((e) => daysUntil(e.exam_date) < 0);

  const row = (e: Exam) => {
    const d = daysUntil(e.exam_date);
    return (
      <li key={e.id} className="flex items-center gap-3 px-4 py-3">
        <div className="grid w-12 shrink-0 place-items-center rounded-md bg-surface-2 py-1 text-center">
          <span className="text-[10px] uppercase text-muted-foreground">{new Date(`${e.exam_date}T00:00:00`).toLocaleDateString("en-GB", { month: "short" })}</span>
          <span className="text-base font-semibold leading-none">{new Date(`${e.exam_date}T00:00:00`).getDate()}</span>
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium">{e.title}</span>
            <Badge>{examKindLabel(e.kind)}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            {e.subject_name ?? "All subjects"} · {formatDay(e.exam_date)}
            {d >= 0 && <span className={cn("ml-1", d <= 7 && "font-medium text-amber")}>· {d === 0 ? "today" : d === 1 ? "tomorrow" : `in ${d} days`}</span>}
            {e.notes && ` · ${e.notes}`}
          </p>
        </div>
        <Menu
          trigger={
            <button type="button" aria-label={`Actions for ${e.title}`} className="grid size-8 place-items-center rounded-md text-muted-foreground hover:bg-muted">
              <MoreHorizontal className="size-4" />
            </button>
          }
          items={[
            { label: "Edit", icon: <Pencil />, onSelect: () => { setExam(e); setOpen(true); } },
            { label: "Delete", icon: <Trash2 />, danger: true, onSelect: () => setDeleting(e) },
          ]}
        />
      </li>
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">Exam dates drive the urgency in your daily study plan.</p>
        <Button size="sm" onClick={() => { setExam(null); setOpen(true); }}>
          <CalendarPlus /> Add exam
        </Button>
      </div>
      {semester.exams.length === 0 ? (
        <EmptyState icon={<CalendarPlus />} title="No exams added" description="Add mid-terms and end-semester exams so ALIP can prioritise the right subjects as they approach." />
      ) : (
        <>
          {upcoming.length > 0 && <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">{upcoming.map(row)}</ul>}
          {past.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-medium text-muted-foreground">Past</h3>
              <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface opacity-75">{past.map(row)}</ul>
            </div>
          )}
        </>
      )}
      <ExamDialog open={open} onOpenChange={setOpen} semesterId={semester.id} subjects={semester.subjects} exam={exam} />
      <ConfirmModal
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete this exam?"
        description={`"${deleting?.title ?? ""}" will be removed from your schedule.`}
        onConfirm={async () => {
          if (deleting) await remove.mutateAsync(deleting.id);
          setDeleting(null);
        }}
      />
    </div>
  );
}

/* ---------------------------------------------------------- semesters -- */

function SemestersList({ onEdit, onNew }: { onEdit: (s: SemesterT) => void; onNew: () => void }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: keys.semesters, queryFn: () => get<SemesterT[]>("/semesters") });
  const [deleting, setDeleting] = useState<SemesterT | null>(null);

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: keys.semesters });
    invalidateLearning(qc);
  };
  const activate = useMutation({
    mutationFn: (id: number) => post(`/semesters/${id}/activate`),
    onSuccess: () => {
      toast.success("Current semester changed");
      refresh();
    },
    onError: (e) => toast.error("Couldn't switch semester", { description: errorMessage(e) }),
  });
  const archive = useMutation({
    mutationFn: (v: { id: number; archived: boolean }) => post(`/semesters/${v.id}/archive`, undefined, { archived: v.archived }),
    onSuccess: (_d, v) => {
      toast.success(v.archived ? "Semester archived" : "Semester restored");
      refresh();
    },
    onError: (e) => toast.error("Couldn't update the semester", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/semesters/${id}`),
    onSuccess: () => {
      toast.success("Semester deleted");
      refresh();
    },
    onError: (e) => toast.error("Couldn't delete the semester", { description: errorMessage(e) }),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Semesters</h2>
        <Button size="sm" variant="secondary" onClick={onNew}>
          <Plus /> New semester
        </Button>
      </div>
      {list.isPending && <Skeleton className="h-28" />}
      {list.isError && <ErrorState error={list.error} onRetry={() => list.refetch()} />}
      {list.isSuccess && list.data.length === 0 && <p className="text-sm text-muted-foreground">You haven't created any semesters yet.</p>}
      {list.isSuccess && list.data.length > 0 && (
        <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
          {list.data.map((s) => (
            <li key={s.id} className={cn("flex items-center gap-3 px-4 py-3", s.archived ? "opacity-70" : "")}>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium">{s.name}</span>
                  {s.is_current === 1 && !s.archived && (
                    <Badge tone="violet">
                      <CheckCircle2 /> Current
                    </Badge>
                  )}
                  {s.archived === 1 && <Badge>Archived</Badge>}
                </div>
                <p className="text-xs text-muted-foreground">
                  {s.subject_count} subject{s.subject_count === 1 ? "" : "s"}
                  {s.progress.total > 0 && ` · ${s.progress.completion_pct}% covered`}
                  {(s.start_date || s.end_date) && ` · ${formatDay(s.start_date)} – ${formatDay(s.end_date)}`}
                </p>
              </div>
              <Menu
                trigger={
                  <button type="button" aria-label={`Actions for ${s.name}`} className="grid size-8 place-items-center rounded-md text-muted-foreground hover:bg-muted">
                    <MoreHorizontal className="size-4" />
                  </button>
                }
                items={[
                  ...(!s.is_current || s.archived ? [{ label: "Make current", icon: <CheckCircle2 />, onSelect: () => activate.mutate(s.id) }] : []),
                  { label: "Edit details", icon: <Pencil />, onSelect: () => onEdit(s) },
                  s.archived
                    ? { label: "Restore", icon: <ArchiveRestore />, onSelect: () => archive.mutate({ id: s.id, archived: false }) }
                    : { label: "Archive", icon: <Archive />, onSelect: () => archive.mutate({ id: s.id, archived: true }) },
                  "separator" as const,
                  { label: "Delete", icon: <Trash2 />, danger: true, onSelect: () => setDeleting(s) },
                ]}
              />
            </li>
          ))}
        </ul>
      )}
      <p className="text-xs text-muted-foreground">Archiving keeps a finished semester's subjects, notes and progress, but removes it from your daily plan.</p>
      <ConfirmModal
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={`Delete ${deleting?.name ?? "semester"}?`}
        description="All of its subjects, units, topics, uploaded materials, timetable and progress will be permanently deleted. Archive it instead if you might need it later."
        confirmLabel="Delete permanently"
        onConfirm={async () => {
          if (deleting) await remove.mutateAsync(deleting.id);
          setDeleting(null);
        }}
      />
    </div>
  );
}
