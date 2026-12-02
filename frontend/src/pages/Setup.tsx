import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, BookOpen, Check, FileText, LayoutDashboard, Pencil, Plus, Trash2, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import { semesterError, SemesterFields, semesterPayload, semesterValues, type SemesterValues } from "@/components/semester/dialogs";
import { CellInput, formatDay, NativeSelect, SUBJECT_KINDS } from "@/components/semester/fields";
import { TimetableReview } from "@/components/semester/TimetableReview";
import { WeekGrid } from "@/components/semester/WeekGrid";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ErrorState, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { Stepper } from "@/components/ui/Navigation";
import { ConfirmModal } from "@/components/ui/Overlay";
import { toast } from "@/components/ui/Toast";
import {
  del,
  errorMessage,
  get,
  patch,
  post,
  type Semester,
  type SemesterDetail,
  type SetupStatus,
  type SubjectCard,
  type SubjectKind,
  type TimetableDraft,
} from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";

const STEPS = [
  { label: "Semester", description: "Dates and details" },
  { label: "Timetable", description: "Upload and review" },
  { label: "Subjects", description: "Confirm your subjects" },
  { label: "Next steps", description: "Syllabus and notes" },
];

function resumeStep(s: SetupStatus) {
  if (!s.has_semester) return 0;
  if (s.timetable_entries === 0 && s.subjects === 0) return 1;
  if (s.subjects_with_structure === 0) return 2;
  return 3;
}

export default function Setup() {
  const status = useQuery({ queryKey: keys.setup, queryFn: () => get<SetupStatus>("/setup/status") });
  const current = useQuery({ queryKey: keys.currentSemester, queryFn: () => get<SemesterDetail | null>("/semesters/current") });
  const [step, setStep] = useState<number | null>(null);

  useEffect(() => {
    if (step === null && status.data) setStep(resumeStep(status.data));
  }, [status.data, step]);

  if (status.isPending || current.isPending || step === null)
    return (
      <div className="space-y-4">
        <Skeleton className="h-14" />
        <Skeleton className="h-72" />
      </div>
    );
  if (status.isError) return <ErrorState error={status.error} onRetry={() => status.refetch()} />;
  if (current.isError) return <ErrorState error={current.error} onRetry={() => current.refetch()} />;

  const sem = current.data;
  const maxReachable = sem ? 3 : 0;

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Set up your semester"
        description="A few minutes now lets ALIP plan what you should study each day. You can change everything later."
      />
      <Card className="mb-6">
        <CardBody>
          <Stepper steps={STEPS} current={step} onStepClick={(i) => i <= maxReachable && setStep(i)} />
        </CardBody>
      </Card>

      {step === 0 && <SemesterStep semester={sem ?? null} onDone={() => setStep(1)} />}
      {step === 1 && sem && <TimetableStep semester={sem} onBack={() => setStep(0)} onDone={() => setStep(2)} />}
      {step === 2 && sem && <SubjectsStep semester={sem} onBack={() => setStep(1)} onDone={() => setStep(3)} />}
      {step === 3 && sem && <NextSteps semester={sem} onBack={() => setStep(2)} />}
    </div>
  );
}

/* ------------------------------------------------------------- step 1 -- */

function SemesterStep({ semester, onDone }: { semester: Semester | null; onDone: () => void }) {
  const qc = useQueryClient();
  const [v, setV] = useState<SemesterValues>(semesterValues(semester ?? { name: "" }));
  const [err, setErr] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: () =>
      semester ? patch<Semester>(`/semesters/${semester.id}`, semesterPayload(v)) : post<Semester>("/semesters", { ...semesterPayload(v), make_current: true }),
    onSuccess: () => {
      toast.success(semester ? "Semester saved" : "Semester created");
      invalidateLearning(qc);
      void qc.invalidateQueries({ queryKey: keys.semesters });
      onDone();
    },
    onError: (e) => setErr(errorMessage(e)),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    const problem = semesterError(v);
    if (problem) return setErr(problem);
    setErr(null);
    save.mutate();
  }

  return (
    <Card>
      <CardHeader
        title={semester ? "Your current semester" : "Which semester are you in?"}
        description={semester ? "Check the details, then continue." : "Exam and semester dates help ALIP pace your study plan."}
      />
      <CardBody>
        <form onSubmit={submit} className="space-y-5" noValidate>
          {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}
          <SemesterFields value={v} onChange={setV} />
          <div className="flex justify-end">
            <Button type="submit" loading={save.isPending}>
              {semester ? "Save and continue" : "Create semester"} {!save.isPending && <ArrowRight />}
            </Button>
          </div>
        </form>
      </CardBody>
    </Card>
  );
}

/* ------------------------------------------------------------- step 2 -- */

function TimetableStep({ semester, onBack, onDone }: { semester: SemesterDetail; onBack: () => void; onDone: () => void }) {
  const qc = useQueryClient();
  const [reimport, setReimport] = useState(false);
  const has = semester.timetable.length > 0;

  // a parsed timetable can carry semester info; fill in only what the student left blank
  const fillSemester = useMutation({
    mutationFn: (d: TimetableDraft) => {
      const s = d.semester;
      const body: Record<string, unknown> = {};
      if (s?.number && !semester.number) body.number = s.number;
      if (s?.academic_year && !semester.academic_year) body.academic_year = s.academic_year;
      return Object.keys(body).length ? patch(`/semesters/${semester.id}`, body) : Promise.resolve(null);
    },
    onSuccess: (r) => r && void qc.invalidateQueries({ queryKey: ["semester"] }),
  });

  const nav = (
    <Button variant="ghost" onClick={onBack}>
      <ArrowLeft /> Back
    </Button>
  );

  if (has && !reimport)
    return (
      <Card>
        <CardHeader title="Your timetable" description={`${semester.timetable.filter((e) => e.kind !== "break").length} class slots saved.`} />
        <CardBody className="space-y-4">
          <WeekGrid entries={semester.timetable} />
          <div className="flex flex-wrap justify-between gap-2">
            {nav}
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => setReimport(true)}>Import again</Button>
              <Button onClick={onDone}>Continue <ArrowRight /></Button>
            </div>
          </div>
        </CardBody>
      </Card>
    );

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-semibold">Upload your timetable</h2>
        <p className="text-sm text-muted-foreground">
          ALIP reads subject names, codes, days, timings, labs and breaks. You'll review and correct the result before anything is saved.
        </p>
      </div>
      <TimetableReview
        semesterId={semester.id}
        hasExisting={has}
        saveLabel="Save and continue"
        onDraft={(d) => fillSemester.mutate(d)}
        onSaved={() => {
          setReimport(false);
          onDone();
        }}
        extraActions={
          <>
            {nav}
            <Button variant="ghost" onClick={onDone}>
              Skip, I'll add subjects manually
            </Button>
          </>
        }
      />
    </div>
  );
}

/* ------------------------------------------------------------- step 3 -- */

function SubjectsStep({ semester, onBack, onDone }: { semester: SemesterDetail; onBack: () => void; onDone: () => void }) {
  const qc = useQueryClient();
  const subjects = semester.subjects;
  const [form, setForm] = useState({ name: "", code: "", kind: "theory" as SubjectKind, exam_date: "" });
  const [editing, setEditing] = useState<number | null>(null);
  const [edit, setEdit] = useState({ name: "", code: "", faculty: "", kind: "theory" as SubjectKind });
  const [deleting, setDeleting] = useState<SubjectCard | null>(null);
  const [examFor, setExamFor] = useState<Record<number, string>>({});

  const refresh = () => {
    invalidateLearning(qc);
    void qc.invalidateQueries({ queryKey: ["subjects"] });
  };
  const add = useMutation({
    mutationFn: () =>
      post("/subjects", {
        semester_id: semester.id,
        name: form.name.trim(),
        code: form.code.trim(),
        kind: form.kind,
        exam_date: form.exam_date || null,
      }),
    onSuccess: () => {
      toast.success(`${form.name.trim()} added`);
      setForm({ name: "", code: "", kind: "theory", exam_date: "" });
      refresh();
    },
    onError: (e) => toast.error("Couldn't add the subject", { description: errorMessage(e) }),
  });
  const update = useMutation({
    mutationFn: (id: number) => patch(`/subjects/${id}`, { name: edit.name.trim(), code: edit.code.trim(), faculty: edit.faculty.trim(), kind: edit.kind }),
    onSuccess: () => {
      setEditing(null);
      refresh();
    },
    onError: (e) => toast.error("Couldn't save the subject", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/subjects/${id}`),
    onSuccess: () => {
      toast.success("Subject removed");
      refresh();
    },
    onError: (e) => toast.error("Couldn't remove the subject", { description: errorMessage(e) }),
  });
  const addExam = useMutation({
    mutationFn: (s: SubjectCard) =>
      post("/exams", { semester_id: semester.id, subject_id: s.id, title: `${s.name} exam`, kind: "end", exam_date: examFor[s.id] }),
    onSuccess: (_d, s) => {
      toast.success(`Exam date set for ${s.name}`);
      setExamFor((m) => ({ ...m, [s.id]: "" }));
      refresh();
    },
    onError: (e) => toast.error("Couldn't save the exam date", { description: errorMessage(e) }),
  });

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader title="Your subjects" description="Rename them to their full names, add any that are missing, and remove ones you don't take." />
        <CardBody className="space-y-3">
          {subjects.length === 0 && <p className="text-sm text-muted-foreground">No subjects yet. Add your first one below.</p>}
          <ul className="divide-y divide-border rounded-lg border border-border">
            {subjects.map((s) =>
              editing === s.id ? (
                <li key={s.id} className="grid gap-2 p-3 sm:grid-cols-[2fr_1fr_1.5fr_1fr_auto]">
                  <CellInput aria-label="Subject name" value={edit.name} maxLength={120} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
                  <CellInput aria-label="Code" placeholder="Code" value={edit.code} maxLength={20} onChange={(e) => setEdit({ ...edit, code: e.target.value })} />
                  <CellInput aria-label="Faculty" placeholder="Faculty" value={edit.faculty} maxLength={80} onChange={(e) => setEdit({ ...edit, faculty: e.target.value })} />
                  <NativeSelect aria-label="Type" value={edit.kind} onChange={(e) => setEdit({ ...edit, kind: e.target.value as SubjectKind })}>
                    {SUBJECT_KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
                  </NativeSelect>
                  <div className="flex gap-1">
                    <Button size="icon-sm" aria-label="Save" disabled={!edit.name.trim()} loading={update.isPending} onClick={() => update.mutate(s.id)}>
                      {!update.isPending && <Check />}
                    </Button>
                    <Button size="icon-sm" variant="ghost" aria-label="Cancel" onClick={() => setEditing(null)}><X /></Button>
                  </div>
                </li>
              ) : (
                <li key={s.id} className="flex flex-wrap items-center gap-3 p-3">
                  <span className="size-2.5 shrink-0 rounded-full" style={{ background: s.color || "var(--primary-base)" }} />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 text-sm font-medium">
                      {s.name}
                      {s.code && <Badge>{s.code}</Badge>}
                      {s.kind === "lab" && <Badge tone="cyan">Lab</Badge>}
                    </div>
                    <p className="text-xs text-muted-foreground">
                      {s.faculty || "No faculty set"} · {s.next_exam ? `Exam ${formatDay(s.next_exam.exam_date)}` : "No exam date"}
                    </p>
                  </div>
                  {!s.next_exam && (
                    <div className="flex items-center gap-1">
                      <CellInput
                        type="date"
                        aria-label={`Exam date for ${s.name}`}
                        className="w-36"
                        value={examFor[s.id] ?? ""}
                        onChange={(e) => setExamFor((m) => ({ ...m, [s.id]: e.target.value }))}
                      />
                      <Button size="sm" variant="secondary" disabled={!examFor[s.id]} onClick={() => addExam.mutate(s)}>Set</Button>
                    </div>
                  )}
                  <Button variant="ghost" size="icon-sm" aria-label={`Edit ${s.name}`} onClick={() => { setEditing(s.id); setEdit({ name: s.name, code: s.code, faculty: s.faculty, kind: s.kind }); }}>
                    <Pencil />
                  </Button>
                  <Button variant="ghost" size="icon-sm" aria-label={`Remove ${s.name}`} onClick={() => setDeleting(s)}>
                    <Trash2 />
                  </Button>
                </li>
              ),
            )}
          </ul>

          <form
            className="grid gap-2 rounded-lg bg-surface-2 p-3 sm:grid-cols-[2fr_1fr_1fr_1.2fr_auto]"
            onSubmit={(e) => {
              e.preventDefault();
              if (form.name.trim()) add.mutate();
            }}
          >
            <CellInput aria-label="New subject name" placeholder="Subject name, e.g. Compiler Design" value={form.name} maxLength={120} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <CellInput aria-label="New subject code" placeholder="Code" value={form.code} maxLength={20} onChange={(e) => setForm({ ...form, code: e.target.value })} />
            <NativeSelect aria-label="New subject type" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value as SubjectKind })}>
              {SUBJECT_KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
            </NativeSelect>
            <CellInput type="date" aria-label="Exam date (optional)" title="Exam date (optional)" value={form.exam_date} onChange={(e) => setForm({ ...form, exam_date: e.target.value })} />
            <Button type="submit" size="sm" className="h-9" disabled={!form.name.trim()} loading={add.isPending}>
              {!add.isPending && <Plus />} Add
            </Button>
          </form>
        </CardBody>
      </Card>
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="ghost" onClick={onBack}><ArrowLeft /> Back</Button>
        <Button onClick={onDone} disabled={subjects.length === 0}>Continue <ArrowRight /></Button>
      </div>
      <ConfirmModal
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title={`Remove ${deleting?.name ?? "subject"}?`}
        description="Its units, topics, uploaded notes and progress will be deleted. Timetable slots stay but are no longer linked to it."
        confirmLabel="Remove"
        onConfirm={async () => {
          if (deleting) await remove.mutateAsync(deleting.id);
          setDeleting(null);
        }}
      />
    </div>
  );
}

/* ------------------------------------------------------------- step 4 -- */

function NextSteps({ semester, onBack }: { semester: SemesterDetail; onBack: () => void }) {
  const navigate = useNavigate();
  const missing = semester.subjects.filter((s) => s.unit_count === 0);
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader
          icon={<BookOpen />}
          title="Add each subject's syllabus"
          description="ALIP turns the syllabus into units and topics. That structure is what your lessons, notes, progress and daily plan are built around."
        />
        <CardBody>
          <ul className="divide-y divide-border rounded-lg border border-border">
            {semester.subjects.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center gap-3 p-3">
                <span className="size-2.5 shrink-0 rounded-full" style={{ background: s.color || "var(--primary-base)" }} />
                <div className="min-w-0 flex-1">
                  <div className="text-sm font-medium">{s.name}</div>
                  <p className="text-xs text-muted-foreground">
                    {s.unit_count > 0 ? `${s.unit_count} units · ${s.progress.total} topics` : "No syllabus yet"}
                    {s.material_count > 0 && ` · ${s.material_count} notes`}
                  </p>
                </div>
                {s.unit_count > 0 ? (
                  <>
                    <Badge tone="success"><Check /> Structured</Badge>
                    <Button variant="ghost" size="sm" asChild><Link to={`/app/subjects/${s.id}`}>Open</Link></Button>
                  </>
                ) : (
                  <Button size="sm" variant="secondary" asChild>
                    <Link to={`/app/subjects/${s.id}/syllabus`}><FileText /> Add syllabus</Link>
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </CardBody>
      </Card>
      <Card>
        <CardBody className="space-y-2 text-sm">
          <p className="font-medium">After that</p>
          <ol className="list-decimal space-y-1 pl-5 text-muted-foreground">
            <li>Upload your notes into the subject, unit or topic they belong to.</li>
            <li>Set your daily study time in Settings so plans stay realistic.</li>
            <li>Open the dashboard each day to see what to study and why.</li>
          </ol>
        </CardBody>
      </Card>
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="ghost" onClick={onBack}><ArrowLeft /> Back</Button>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" asChild><Link to="/app/settings">Study preferences</Link></Button>
          <Button onClick={() => navigate("/app")}>
            <LayoutDashboard /> {missing.length ? "Go to dashboard" : "Finish setup"}
          </Button>
        </div>
      </div>
    </div>
  );
}
