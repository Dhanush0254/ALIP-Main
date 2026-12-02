import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useEffect, useState, type ChangeEvent, type FormEvent } from "react";

import { CellInput, ENTRY_KINDS, EXAM_KINDS, NativeSelect } from "@/components/semester/fields";
import { Button } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/Field";
import { ConfirmModal, Modal } from "@/components/ui/Overlay";
import { toast } from "@/components/ui/Toast";
import {
  DAYS,
  del,
  errorMessage,
  patch,
  post,
  type EntryKind,
  type Exam,
  type ExamKind,
  type Semester,
  type SubjectCard,
  type TimetableEntry,
} from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";

/* ------------------------------------------------------------- semester -- */

export interface SemesterValues {
  name: string;
  number: string;
  academic_year: string;
  start_date: string;
  end_date: string;
}

export function semesterValues(s?: Partial<Semester> | null): SemesterValues {
  return {
    name: s?.name ?? "",
    number: s?.number ? String(s.number) : "",
    academic_year: s?.academic_year ?? "",
    start_date: s?.start_date ?? "",
    end_date: s?.end_date ?? "",
  };
}

export function semesterPayload(v: SemesterValues) {
  return {
    name: v.name.trim(),
    number: v.number ? Number(v.number) : null,
    academic_year: v.academic_year.trim(),
    start_date: v.start_date || null,
    end_date: v.end_date || null,
  };
}

export function semesterError(v: SemesterValues) {
  if (!v.name.trim()) return "Give the semester a name, e.g. “Semester 5”.";
  if (v.number && (Number(v.number) < 1 || Number(v.number) > 12)) return "Semester number must be between 1 and 12.";
  if (v.start_date && v.end_date && v.end_date < v.start_date) return "The end date must be after the start date.";
  return null;
}

/** Fields for semester details (used by the setup wizard and the edit/create modals). */
export function SemesterFields({ value, onChange }: { value: SemesterValues; onChange: (v: SemesterValues) => void }) {
  const set = (k: keyof SemesterValues) => (e: ChangeEvent<HTMLInputElement>) => onChange({ ...value, [k]: e.target.value });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <FormField label="Semester name">
        {(p) => <Input {...p} value={value.name} onChange={set("name")} placeholder="Semester 5" maxLength={80} required />}
      </FormField>
      <div className="grid grid-cols-2 gap-3">
        <FormField label="Number">
          {(p) => <Input {...p} type="number" min={1} max={12} value={value.number} onChange={set("number")} placeholder="5" />}
        </FormField>
        <FormField label="Academic year">
          {(p) => <Input {...p} value={value.academic_year} onChange={set("academic_year")} placeholder="2026-27" maxLength={20} />}
        </FormField>
      </div>
      <FormField label="Starts on">{(p) => <Input {...p} type="date" value={value.start_date} onChange={set("start_date")} />}</FormField>
      <FormField label="Ends on">{(p) => <Input {...p} type="date" value={value.end_date} onChange={set("end_date")} />}</FormField>
    </div>
  );
}

/** Create a new semester (open=true, semester=null) or edit an existing one. */
export function SemesterDialog({
  open,
  onOpenChange,
  semester,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  semester: Semester | null;
}) {
  const qc = useQueryClient();
  const [v, setV] = useState<SemesterValues>(semesterValues(semester));
  const [makeCurrent, setMakeCurrent] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (open) {
      setV(semesterValues(semester));
      setErr(null);
      setMakeCurrent(true);
    }
  }, [open, semester]);

  const save = useMutation({
    mutationFn: () =>
      semester
        ? patch<Semester>(`/semesters/${semester.id}`, semesterPayload(v))
        : post<Semester>("/semesters", { ...semesterPayload(v), make_current: makeCurrent }),
    onSuccess: () => {
      toast.success(semester ? "Semester updated" : "Semester created");
      void qc.invalidateQueries({ queryKey: ["semesters"] });
      invalidateLearning(qc);
      onOpenChange(false);
    },
    onError: (e) => setErr(errorMessage(e)),
  });

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const problem = semesterError(v);
    if (problem) return setErr(problem);
    save.mutate();
  }

  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title={semester ? "Edit semester" : "New semester"}
      className="max-w-xl"
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button loading={save.isPending} onClick={() => submit()}>{semester ? "Save changes" : "Create semester"}</Button>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}
        <SemesterFields value={v} onChange={setV} />
        {!semester && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={makeCurrent} onChange={(e) => setMakeCurrent(e.target.checked)} className="size-4 accent-[var(--primary-base)]" />
            Make this my current semester
          </label>
        )}
        <button type="submit" className="sr-only">Save</button>
      </form>
    </Modal>
  );
}

/* --------------------------------------------------------- timetable entry */

export function EntryDialog({
  open,
  onOpenChange,
  semesterId,
  subjects,
  entry,
  defaultDay = 0,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  semesterId: number;
  subjects: SubjectCard[];
  entry: TimetableEntry | null;
  defaultDay?: number;
}) {
  const qc = useQueryClient();
  const blank = { day: defaultDay, start_time: "09:00", end_time: "09:50", subject_id: "", label: "", kind: "class" as EntryKind, room: "" };
  const [v, setV] = useState(blank);
  const [err, setErr] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);

  useEffect(() => {
    if (!open) return;
    setErr(null);
    setV(
      entry
        ? { day: entry.day, start_time: entry.start_time, end_time: entry.end_time, subject_id: entry.subject_id ? String(entry.subject_id) : "", label: entry.label, kind: entry.kind, room: entry.room ?? "" }
        : { ...blank, day: defaultDay },
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, entry, defaultDay]);

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["semester"] });
    void qc.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const save = useMutation({
    mutationFn: () => {
      const subject = subjects.find((s) => String(s.id) === v.subject_id);
      const body = {
        day: v.day,
        start_time: v.start_time,
        end_time: v.end_time,
        subject_id: v.kind === "break" ? null : subject?.id ?? null,
        label: (v.label || subject?.name || (v.kind === "break" ? "Break" : "")).trim(),
        kind: v.kind,
        room: v.room.trim(),
      };
      return entry ? patch(`/timetable/entries/${entry.id}`, body) : post("/timetable/entries", { ...body, semester_id: semesterId });
    },
    onSuccess: () => {
      toast.success(entry ? "Class updated" : "Class added");
      refresh();
      onOpenChange(false);
    },
    onError: (e) => setErr(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: () => del(`/timetable/entries/${entry!.id}`),
    onSuccess: () => {
      toast.success("Class removed");
      refresh();
      onOpenChange(false);
    },
    onError: (e) => toast.error("Couldn't remove it", { description: errorMessage(e) }),
  });

  function submit() {
    if (!/^\d{2}:\d{2}$/.test(v.start_time) || !/^\d{2}:\d{2}$/.test(v.end_time)) return setErr("Enter start and end times.");
    if (v.end_time <= v.start_time) return setErr("The class must end after it starts.");
    if (v.kind !== "break" && !v.subject_id && !v.label.trim()) return setErr("Choose a subject or type a label.");
    save.mutate();
  }

  return (
    <>
      <Modal
        open={open}
        onOpenChange={onOpenChange}
        title={entry ? "Edit class" : "Add class"}
        footer={
          <>
            {entry && (
              <Button variant="ghost" className="mr-auto text-danger" onClick={() => setConfirm(true)}>
                <Trash2 /> Delete
              </Button>
            )}
            <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
            <Button loading={save.isPending} onClick={submit}>Save</Button>
          </>
        }
      >
        <div className="space-y-4">
          {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}
          <div className="grid grid-cols-2 gap-3">
            <label className="space-y-1.5 text-sm font-medium">
              Day
              <NativeSelect value={v.day} onChange={(e) => setV({ ...v, day: Number(e.target.value) })}>
                {DAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
              </NativeSelect>
            </label>
            <label className="space-y-1.5 text-sm font-medium">
              Type
              <NativeSelect value={v.kind} onChange={(e) => setV({ ...v, kind: e.target.value as EntryKind })}>
                {ENTRY_KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
              </NativeSelect>
            </label>
            <label className="space-y-1.5 text-sm font-medium">
              Starts
              <CellInput type="time" value={v.start_time} onChange={(e) => setV({ ...v, start_time: e.target.value })} />
            </label>
            <label className="space-y-1.5 text-sm font-medium">
              Ends
              <CellInput type="time" value={v.end_time} onChange={(e) => setV({ ...v, end_time: e.target.value })} />
            </label>
          </div>
          {v.kind !== "break" && (
            <label className="block space-y-1.5 text-sm font-medium">
              Subject
              <NativeSelect value={v.subject_id} onChange={(e) => setV({ ...v, subject_id: e.target.value })}>
                <option value="">— Not linked to a subject —</option>
                {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </NativeSelect>
            </label>
          )}
          <div className="grid grid-cols-2 gap-3">
            <label className="space-y-1.5 text-sm font-medium">
              Label <span className="font-normal text-muted-foreground">(optional)</span>
              <CellInput value={v.label} maxLength={120} placeholder={v.kind === "break" ? "Lunch" : "e.g. DBMS"} onChange={(e) => setV({ ...v, label: e.target.value })} />
            </label>
            <label className="space-y-1.5 text-sm font-medium">
              Room <span className="font-normal text-muted-foreground">(optional)</span>
              <CellInput value={v.room} maxLength={40} placeholder="B-204" onChange={(e) => setV({ ...v, room: e.target.value })} />
            </label>
          </div>
        </div>
      </Modal>
      <ConfirmModal
        open={confirm}
        onOpenChange={setConfirm}
        title="Delete this class?"
        description="It will be removed from your weekly timetable."
        onConfirm={() => remove.mutateAsync()}
      />
    </>
  );
}

/* ----------------------------------------------------------------- exams -- */

export function ExamDialog({
  open,
  onOpenChange,
  semesterId,
  subjects,
  exam,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  semesterId: number;
  subjects: SubjectCard[];
  exam: Exam | null;
}) {
  const qc = useQueryClient();
  const [v, setV] = useState({ title: "", kind: "mid" as ExamKind, exam_date: "", subject_id: "", notes: "" });
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (!open) return;
    setErr(null);
    setV(
      exam
        ? { title: exam.title, kind: exam.kind, exam_date: exam.exam_date, subject_id: exam.subject_id ? String(exam.subject_id) : "", notes: exam.notes ?? "" }
        : { title: "", kind: "mid", exam_date: "", subject_id: "", notes: "" },
    );
  }, [open, exam]);

  const save = useMutation({
    mutationFn: () => {
      const body = { title: v.title.trim(), kind: v.kind, exam_date: v.exam_date, subject_id: v.subject_id ? Number(v.subject_id) : null, notes: v.notes.trim() };
      return exam ? patch(`/exams/${exam.id}`, body) : post("/exams", { ...body, semester_id: semesterId });
    },
    onSuccess: () => {
      toast.success(exam ? "Exam updated" : "Exam added", { description: "Your study plan now accounts for it." });
      invalidateLearning(qc);
      onOpenChange(false);
    },
    onError: (e) => setErr(errorMessage(e)),
  });

  function submit() {
    if (!v.title.trim()) return setErr("Give the exam a title, e.g. “Mid-term 1”.");
    if (!v.exam_date) return setErr("Choose the exam date.");
    save.mutate();
  }

  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title={exam ? "Edit exam" : "Add exam"}
      description="Upcoming exams raise the priority of their subject's topics in your daily plan."
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button loading={save.isPending} onClick={submit}>Save</Button>
        </>
      }
    >
      <div className="space-y-4">
        {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}
        <FormField label="Title">
          {(p) => <Input {...p} value={v.title} maxLength={100} placeholder="Mid-term 1" onChange={(e) => setV({ ...v, title: e.target.value })} />}
        </FormField>
        <div className="grid grid-cols-2 gap-3">
          <label className="space-y-1.5 text-sm font-medium">
            Type
            <NativeSelect value={v.kind} onChange={(e) => setV({ ...v, kind: e.target.value as ExamKind })}>
              {EXAM_KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
            </NativeSelect>
          </label>
          <label className="space-y-1.5 text-sm font-medium">
            Date
            <CellInput type="date" value={v.exam_date} onChange={(e) => setV({ ...v, exam_date: e.target.value })} />
          </label>
        </div>
        <label className="block space-y-1.5 text-sm font-medium">
          Applies to
          <NativeSelect value={v.subject_id} onChange={(e) => setV({ ...v, subject_id: e.target.value })}>
            <option value="">All subjects (semester-wide)</option>
            {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </NativeSelect>
        </label>
        <FormField label="Notes (optional)">
          {(p) => <Input {...p} value={v.notes} maxLength={300} placeholder="Units 1–3, room 204" onChange={(e) => setV({ ...v, notes: e.target.value })} />}
        </FormField>
      </div>
    </Modal>
  );
}
