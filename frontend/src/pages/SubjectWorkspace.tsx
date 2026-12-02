import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Clock,
  FolderPlus,
  Layers,
  Loader2,
  MessageSquareText,
  MoreHorizontal,
  Pencil,
  Plus,
  ScrollText,
  Trash2,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { AddInline, EXAM_KINDS, InlineEdit, MoveButtons, ProgressSummary, SubjectFormModal, formValuesToBody, subjectFormFrom, swap } from "@/components/subjects/common";
import { TopicList, useStructureMutation } from "@/components/subjects/TopicList";
import { MaterialList, MaterialUploader } from "@/components/study/Materials";
import { TutorPanel } from "@/components/study/TutorPanel";
import { useBreadcrumb } from "@/components/ui/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button, IconButton } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { FormField, Input } from "@/components/ui/Field";
import { ConfirmModal, Drawer } from "@/components/ui/Overlay";
import { Menu } from "@/components/ui/Popups";
import { Select } from "@/components/ui/Select";
import { TabPanel, Tabs } from "@/components/ui/Navigation";
import { toast } from "@/components/ui/Toast";
import {
  DAYS_SHORT,
  del,
  errorMessage,
  get,
  localToday,
  openMaterialFile,
  patch,
  post,
  type Exam,
  type SubjectDetail,
  type UnitNode,
} from "@/lib/api";
import { daysLabel, invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { formatDate } from "@/lib/utils";

export default function SubjectWorkspace() {
  const { subjectId } = useParams();
  const id = Number(subjectId);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [tab, setTab] = useState("structure");
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [tutorOpen, setTutorOpen] = useState(false);

  const detail = useQuery({
    queryKey: keys.subject(id),
    queryFn: () => get<SubjectDetail>(`/subjects/${id}`, { date: localToday() }),
    enabled: Number.isFinite(id),
  });
  useBreadcrumb(detail.data?.name);

  const update = useMutation({
    mutationFn: (body: Record<string, unknown>) => patch<SubjectDetail>(`/subjects/${id}`, body),
    onSuccess: (d) => {
      qc.setQueryData(keys.subject(id), d);
      invalidateLearning(qc);
      setEditing(false);
      toast.success("Subject updated");
    },
    onError: (e) => toast.error("Couldn't update the subject", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: () => del(`/subjects/${id}`),
    onSuccess: () => {
      toast.success("Subject deleted");
      invalidateLearning(qc);
      navigate("/app/subjects");
    },
    onError: (e) => toast.error("Couldn't delete the subject", { description: errorMessage(e) }),
  });

  if (detail.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-64" />
      </div>
    );
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => detail.refetch()} />;
  const s = detail.data;

  return (
    <div className="space-y-6">
      {/* header */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="inline-block size-2.5 rounded-full" style={{ background: s.color || "var(--primary-base)" }} />
            <Link to="/app/subjects" className="hover:underline">
              {s.semester.name}
            </Link>
            {s.kind !== "theory" && <Badge>{s.kind === "lab" ? "Lab" : "Other"}</Badge>}
          </div>
          <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{s.name}</h1>
          <p className="text-sm text-muted-foreground">
            {[s.code, s.credits != null ? `${s.credits} credits` : null, s.faculty].filter(Boolean).join(" · ") || "Add the code, credits and faculty with Edit."}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" onClick={() => setTutorOpen(true)}>
            <MessageSquareText /> Ask tutor
          </Button>
          <Button variant="secondary" onClick={() => setEditing(true)}>
            <Pencil /> Edit
          </Button>
          <Menu
            trigger={
              <IconButton label="More subject actions" variant="secondary">
                <MoreHorizontal />
              </IconButton>
            }
            items={[
              { label: s.unit_count ? "Re-import syllabus" : "Import syllabus", icon: <ScrollText />, onSelect: () => navigate(`/app/subjects/${id}/syllabus`) },
              "separator",
              { label: "Delete subject", icon: <Trash2 />, danger: true, onSelect: () => setDeleting(true) },
            ]}
          />
        </div>
      </div>

      {/* summary strip */}
      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardBody className="space-y-2">
            <h2 className="text-xs font-medium text-muted-foreground">Syllabus progress</h2>
            <ProgressSummary progress={s.progress} />
          </CardBody>
        </Card>
        <ExamsCard subject={s} />
        <ClassesCard subject={s} />
      </div>

      <Tabs
        value={tab}
        onValueChange={setTab}
        tabs={[
          { value: "structure", label: "Units & topics", count: s.units.length },
          { value: "syllabus", label: "Syllabus" },
          { value: "materials", label: "Materials", count: s.material_count },
        ]}
      >
        <TabPanel value="structure">
          <StructureTab subject={s} />
        </TabPanel>
        <TabPanel value="syllabus">
          <SyllabusTab subject={s} onSaveObjectives={(objectives) => update.mutate({ objectives })} saving={update.isPending} />
        </TabPanel>
        <TabPanel value="materials" className="space-y-4">
          <MaterialUploader scope={{ subjectId: id }} label={s.name} compact />
          <p className="text-xs text-muted-foreground">
            Notes added here apply to the whole subject. To attach notes to a specific unit or topic, upload them from that unit or topic page.
          </p>
          <MaterialList scope={{ subjectId: id }} emptyHint="Upload lecture notes, textbook chapters or photos of handwritten notes." />
        </TabPanel>
      </Tabs>

      <SubjectFormModal
        open={editing}
        onOpenChange={setEditing}
        title="Edit subject"
        initial={subjectFormFrom(s)}
        submitLabel="Save"
        pending={update.isPending}
        onSubmit={(v) => update.mutate(formValuesToBody(v))}
      />
      <ConfirmModal
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete ${s.name}?`}
        description="All of its units, topics, materials, progress and planned tasks are deleted permanently."
        onConfirm={() => remove.mutateAsync()}
      />
      <Drawer open={tutorOpen} onOpenChange={setTutorOpen} title="Tutor" hideTitle className="w-[min(100vw,32rem)] [&>div:last-child]:p-0">
        <TutorPanel context={{ subjectId: id }} contextLabel={s.name} className="h-[calc(100dvh-1rem)]" />
      </Drawer>
    </div>
  );
}

/* ---------------------------------------------------------- exams card -- */

function ExamsCard({ subject }: { subject: SubjectDetail }) {
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [date, setDate] = useState("");
  const [kind, setKind] = useState("mid");
  const today = localToday();
  const upcoming = subject.exams.filter((e) => e.exam_date >= today);

  const add = useMutation({
    mutationFn: () =>
      post<Exam>("/exams", { semester_id: subject.semester_id, subject_id: subject.id, title: title.trim(), kind, exam_date: date }),
    onSuccess: () => {
      toast.success("Exam added", { description: "Your study plan will prioritise this subject as it approaches." });
      setAdding(false);
      setTitle("");
      setDate("");
      invalidateLearning(qc);
    },
    onError: (e) => toast.error("Couldn't add the exam", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: (examId: number) => del(`/exams/${examId}`),
    onSuccess: () => invalidateLearning(qc),
    onError: (e) => toast.error("Couldn't remove the exam", { description: errorMessage(e) }),
  });

  const daysTo = (d: string) => Math.round((new Date(d).getTime() - new Date(today).getTime()) / 86400000);

  return (
    <Card>
      <CardBody className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-medium text-muted-foreground">Exams</h2>
          {!adding && (
            <Button variant="link" size="sm" onClick={() => setAdding(true)}>
              <Plus className="size-3.5" /> Add
            </Button>
          )}
        </div>
        {adding ? (
          <form
            className="space-y-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (title.trim() && date) add.mutate();
            }}
          >
            <Input aria-label="Exam title" placeholder={`${subject.name} mid-1`} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} className="h-8" />
            <div className="flex gap-2">
              <Input aria-label="Exam date" type="date" value={date} onChange={(e) => setDate(e.target.value)} wrapperClassName="flex-1" className="h-8" />
              <Select aria-label="Exam type" value={kind} onValueChange={setKind} options={EXAM_KINDS} className="w-32" />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" size="sm" variant="ghost" onClick={() => setAdding(false)}>
                Cancel
              </Button>
              <Button type="submit" size="sm" disabled={!title.trim() || !date} loading={add.isPending}>
                Save
              </Button>
            </div>
          </form>
        ) : upcoming.length === 0 ? (
          <p className="text-sm text-muted-foreground">No upcoming exams.</p>
        ) : (
          <ul className="space-y-1.5">
            {upcoming.slice(0, 4).map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0">
                  <span className="block truncate font-medium">{e.title}</span>
                  <span className="text-xs text-muted-foreground">
                    {formatDate(e.exam_date)} · {daysLabel(daysTo(e.exam_date))}
                    {e.subject_id === null && " · all subjects"}
                  </span>
                </span>
                {e.subject_id !== null && (
                  <IconButton label={`Remove ${e.title}`} size="icon-sm" onClick={() => remove.mutate(e.id)}>
                    <Trash2 />
                  </IconButton>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}

function ClassesCard({ subject }: { subject: SubjectDetail }) {
  return (
    <Card>
      <CardBody className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-medium text-muted-foreground">Weekly classes</h2>
          <Link to="/app/semester" className="text-xs text-violet-ink hover:underline">
            Timetable
          </Link>
        </div>
        {subject.classes.length === 0 ? (
          <p className="text-sm text-muted-foreground">Not in your timetable yet.</p>
        ) : (
          <ul className="flex flex-wrap gap-1.5">
            {subject.classes.map((c, i) => (
              <li key={i} className="inline-flex items-center gap-1 rounded-md bg-surface-2 px-2 py-1 text-xs">
                <Clock className="size-3 text-muted-foreground" />
                <span className="font-medium">{DAYS_SHORT[c.day]}</span> {c.start_time}–{c.end_time}
                {c.kind === "lab" && <span className="text-teal">lab</span>}
                {c.room && <span className="text-muted-foreground">· {c.room}</span>}
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  );
}

/* ------------------------------------------------------ structure tab -- */

function StructureTab({ subject }: { subject: SubjectDetail }) {
  const [addingUnit, setAddingUnit] = useState(false);
  const reorder = useStructureMutation((ids: number[]) => post(`/subjects/${subject.id}/units/reorder`, { ids }), "Couldn't reorder units");
  const addUnit = useStructureMutation(
    (title: string) => post(`/subjects/${subject.id}/units`, { title }),
    "Couldn't add the unit",
    () => setAddingUnit(false),
  );
  const unitRefs = subject.units.map((u, i) => ({ id: u.id, title: `Unit ${i + 1}: ${u.title}` }));

  if (subject.units.length === 0 && !addingUnit)
    return (
      <EmptyState
        icon={<Layers />}
        title="No units yet"
        description="Import the syllabus to generate units and topics automatically, or build the structure by hand."
        action={
          <>
            <Button asChild>
              <Link to={`/app/subjects/${subject.id}/syllabus`}>
                <ScrollText /> Import syllabus
              </Link>
            </Button>
            <Button variant="secondary" onClick={() => setAddingUnit(true)}>
              <FolderPlus /> Add unit manually
            </Button>
          </>
        }
      />
    );

  return (
    <div className="space-y-4">
      {subject.units.map((u, i) => (
        <UnitBlock
          key={u.id}
          unit={u}
          index={i}
          count={subject.units.length}
          units={unitRefs}
          reordering={reorder.isPending}
          onMove={(d) => reorder.mutate(swap(subject.units, i, i + d).map((x) => x.id))}
        />
      ))}
      {addingUnit ? (
        <Card>
          <CardBody>
            <AddInline
              placeholder="Unit title, e.g. Transaction management"
              label="Add unit"
              autoFocus
              pending={addUnit.isPending}
              onAdd={(t) => addUnit.mutateAsync(t)}
              onCancel={() => setAddingUnit(false)}
            />
          </CardBody>
        </Card>
      ) : (
        <Button variant="secondary" onClick={() => setAddingUnit(true)}>
          <FolderPlus /> Add unit
        </Button>
      )}
    </div>
  );
}

function UnitBlock({
  unit,
  index,
  count,
  units,
  reordering,
  onMove,
}: {
  unit: UnitNode;
  index: number;
  count: number;
  units: { id: number; title: string }[];
  reordering: boolean;
  onMove: (d: number) => void;
}) {
  const [renaming, setRenaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const rename = useStructureMutation((title: string) => patch(`/units/${unit.id}`, { title }), "Couldn't rename the unit", () => setRenaming(false));
  const remove = useStructureMutation(() => del(`/units/${unit.id}`), "Couldn't delete the unit", () => toast.success("Unit deleted"));

  return (
    <Card>
      <div className="flex flex-col gap-2 border-b border-border px-4 py-3 sm:flex-row sm:items-center">
        <div className="min-w-0 flex-1">
          {renaming ? (
            <InlineEdit value={unit.title} editing label="Unit title" saving={rename.isPending} onCancel={() => setRenaming(false)} onSave={(v) => rename.mutate(v)} />
          ) : (
            <>
              <div className="text-xs font-medium text-muted-foreground">
                Unit {index + 1}
                {unit.hours ? ` · ${unit.hours} hours` : ""}
                {unit.material_count > 0 && ` · ${unit.material_count} material${unit.material_count === 1 ? "" : "s"} in this unit`}
              </div>
              <Link to={`/app/units/${unit.id}`} className="text-[15px] font-semibold hover:underline">
                {unit.title}
              </Link>
            </>
          )}
        </div>
        <div className="flex items-center gap-3">
          <ProgressSummary progress={unit.progress} showLegend={false} className="w-40" />
          <div className="flex items-center">
            <MoveButtons label={`unit ${index + 1}`} first={index === 0} last={index === count - 1} disabled={reordering} onUp={() => onMove(-1)} onDown={() => onMove(1)} />
            <Menu
              trigger={
                <IconButton label={`More actions for unit ${index + 1}`} size="icon-sm">
                  <MoreHorizontal />
                </IconButton>
              }
              items={[
                { label: "Rename", icon: <Pencil />, onSelect: () => setRenaming(true) },
                "separator",
                { label: "Delete unit", icon: <Trash2 />, danger: true, onSelect: () => setDeleting(true) },
              ]}
            />
          </div>
        </div>
      </div>
      <TopicList unitId={unit.id} topics={unit.topics} units={units} />
      <ConfirmModal
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete unit "${unit.title}"?`}
        description={`Its ${unit.topics.length} topic(s) and their progress are deleted. Materials uploaded to the unit stay with the subject.`}
        onConfirm={() => remove.mutateAsync(undefined)}
      />
    </Card>
  );
}

/* ------------------------------------------------------- syllabus tab -- */

function SyllabusTab({
  subject,
  onSaveObjectives,
  saving,
}: {
  subject: SubjectDetail;
  onSaveObjectives: (v: string) => void;
  saving: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(subject.objectives ?? "");
  const objectives = (subject.objectives ?? "").split("\n").filter((l) => l.trim());

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
      <Card>
        <CardHeader
          title="Syllabus files"
          description="The syllabus is turned into units and topics that you review before saving."
          action={
            <Button size="sm" asChild>
              <Link to={`/app/subjects/${subject.id}/syllabus`}>
                <ScrollText /> {subject.syllabus_documents.length || subject.unit_count ? "Import again" : "Import syllabus"}
              </Link>
            </Button>
          }
        />
        <CardBody>
          {subject.syllabus_documents.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              {subject.unit_count ? "The structure was entered manually or from pasted text." : "No syllabus uploaded yet."}
            </p>
          ) : (
            <ul className="divide-y divide-border rounded-lg border border-border">
              {subject.syllabus_documents.map((d) => (
                <li key={d.id} className="flex items-center gap-3 px-3 py-2.5 text-sm">
                  {d.status === "ready" ? (
                    <CheckCircle2 className="size-4 shrink-0 text-success" />
                  ) : d.status === "queued" || d.status === "processing" ? (
                    <Loader2 className="size-4 shrink-0 animate-spin text-muted-foreground" />
                  ) : (
                    <AlertTriangle className="size-4 shrink-0 text-amber" />
                  )}
                  <button
                    type="button"
                    onClick={() => void openMaterialFile(d.id, d.name).catch((e) => toast.error("Couldn't open file", { description: errorMessage(e) }))}
                    className="min-w-0 flex-1 truncate text-left hover:underline"
                  >
                    {d.name}
                  </button>
                  <span className="shrink-0 text-xs text-muted-foreground">{formatDate(d.uploaded_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>
      <Card>
        <CardHeader
          title="Course objectives"
          description="Shown as learning goals across this subject."
          action={
            !editing && (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => {
                  setText(subject.objectives ?? "");
                  setEditing(true);
                }}
              >
                <Pencil /> Edit
              </Button>
            )
          }
        />
        <CardBody>
          {editing ? (
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault();
                onSaveObjectives(text);
                setEditing(false);
              }}
            >
              <FormField label="One objective per line">
                {(p) => (
                  <textarea
                    {...p}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    rows={6}
                    maxLength={3000}
                    className="field w-full px-3 py-2 text-sm outline-none"
                  />
                )}
              </FormField>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(false)}>
                  Cancel
                </Button>
                <Button type="submit" size="sm" loading={saving}>
                  Save
                </Button>
              </div>
            </form>
          ) : objectives.length ? (
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              {objectives.map((o, i) => (
                <li key={i}>{o}</li>
              ))}
            </ol>
          ) : (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <CalendarClock className="size-4" /> No objectives recorded.
            </p>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
