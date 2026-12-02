import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, CalendarDays, FileText, Layers, Plus, RotateCcw, ScrollText } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { UnassignedMaterials } from "@/components/study/UnassignedMaterials";
import { ExamChip, MoveButtons, ProgressSummary, SubjectFormModal, formValuesToBody, subjectFormFrom, swap } from "@/components/subjects/common";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CardsSkeleton, EmptyState, ErrorState } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { toast } from "@/components/ui/Toast";
import { errorMessage, get, localToday, post, type SemesterDetail, type SubjectCard, type SubjectDetail } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";

export default function Subjects() {
  const qc = useQueryClient();
  const [adding, setAdding] = useState(false);

  const semester = useQuery({
    queryKey: keys.currentSemester,
    queryFn: () => get<SemesterDetail | null>("/semesters/current"),
  });
  const semId = semester.data?.id;
  const subjects = useQuery({
    queryKey: keys.subjects(semId ?? 0),
    queryFn: () => get<SubjectCard[]>(`/semesters/${semId}/subjects`, { date: localToday() }),
    enabled: !!semId,
  });

  const create = useMutation({
    mutationFn: (v: ReturnType<typeof subjectFormFrom>) =>
      post<SubjectDetail>("/subjects", { ...formValuesToBody(v), semester_id: semId, exam_date: v.exam_date || null }),
    onSuccess: (s) => {
      toast.success(`${s.name} added`, { description: "Next, add its syllabus to build units and topics." });
      setAdding(false);
      invalidateLearning(qc);
    },
    onError: (e) => toast.error("Couldn't add the subject", { description: errorMessage(e) }),
  });

  const reorder = useMutation({
    mutationFn: (ids: number[]) => post(`/semesters/${semId}/subjects/reorder`, { ids }),
    onMutate: async (ids) => {
      const key = keys.subjects(semId ?? 0);
      const prev = qc.getQueryData<SubjectCard[]>(key);
      if (prev) qc.setQueryData(key, ids.map((id) => prev.find((s) => s.id === id)!).filter(Boolean));
      return { prev };
    },
    onError: (e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(keys.subjects(semId ?? 0), ctx.prev);
      toast.error("Couldn't reorder", { description: errorMessage(e) });
    },
    onSettled: () => void qc.invalidateQueries({ queryKey: ["subjects"] }),
  });

  if (semester.isPending) return <CardsSkeleton count={6} />;
  if (semester.isError) return <ErrorState error={semester.error} onRetry={() => semester.refetch()} />;
  if (!semester.data)
    return (
      <>
        <PageHeader title="My Subjects" />
        <EmptyState
          icon={<CalendarDays />}
          title="Set up your semester first"
          description="Create your semester and upload your timetable - ALIP will pick up your subjects from it."
          action={
            <Button asChild>
              <Link to="/app/setup">Start setup</Link>
            </Button>
          }
        />
      </>
    );

  const list = subjects.data ?? [];

  return (
    <div>
      <PageHeader
        eyebrow={semester.data.name}
        title="My Subjects"
        description="Each subject holds its syllabus, units, topics and your study materials."
        actions={
          <Button onClick={() => setAdding(true)}>
            <Plus /> Add subject
          </Button>
        }
      />

      {subjects.isPending ? (
        <CardsSkeleton count={6} />
      ) : subjects.isError ? (
        <ErrorState error={subjects.error} onRetry={() => subjects.refetch()} />
      ) : list.length === 0 ? (
        <EmptyState
          icon={<BookOpen />}
          title="No subjects yet"
          description="Add subjects manually, or import your timetable to create them automatically."
          action={
            <>
              <Button onClick={() => setAdding(true)}>
                <Plus /> Add subject
              </Button>
              <Button variant="secondary" asChild>
                <Link to="/app/semester/timetable/import">Import timetable</Link>
              </Button>
            </>
          }
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {list.map((s, i) => (
            <li key={s.id}>
              <SubjectCardView
                s={s}
                first={i === 0}
                last={i === list.length - 1}
                reordering={reorder.isPending}
                onMove={(d) => reorder.mutate(swap(list, i, i + d).map((x) => x.id))}
              />
            </li>
          ))}
        </ul>
      )}

      {list.length > 0 && (
        <div className="mt-8">
          <UnassignedMaterials subjects={list} />
        </div>
      )}

      <SubjectFormModal
        open={adding}
        onOpenChange={setAdding}
        title="Add subject"
        initial={subjectFormFrom()}
        withExam
        submitLabel="Add subject"
        pending={create.isPending}
        onSubmit={(v) => create.mutate(v)}
      />
    </div>
  );
}

function SubjectCardView({
  s,
  first,
  last,
  reordering,
  onMove,
}: {
  s: SubjectCard;
  first: boolean;
  last: boolean;
  reordering: boolean;
  onMove: (delta: number) => void;
}) {
  const structured = s.unit_count > 0;
  return (
    <Card className="flex h-full flex-col overflow-hidden">
      <div className="h-1" style={{ background: s.color || "var(--primary-base)" }} aria-hidden />
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <Link to={`/app/subjects/${s.id}`} className="block text-[15px] font-semibold leading-snug hover:underline">
              {s.name}
            </Link>
            <p className="mt-0.5 truncate text-xs text-muted-foreground">
              {[s.code, s.credits != null ? `${s.credits} credits` : null, s.faculty].filter(Boolean).join(" · ") || "No details yet"}
            </p>
          </div>
          <div className="flex shrink-0 items-center">
            {s.kind !== "theory" && <Badge className="mr-1">{s.kind === "lab" ? "Lab" : "Other"}</Badge>}
            <MoveButtons label={s.name} first={first} last={last} disabled={reordering} onUp={() => onMove(-1)} onDown={() => onMove(1)} />
          </div>
        </div>

        {structured ? (
          <ProgressSummary progress={s.progress} />
        ) : (
          <div className="rounded-lg bg-surface-2 p-3 text-xs text-muted-foreground">
            No syllabus yet. Add it to split this subject into units and topics.
          </div>
        )}

        <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Layers className="size-3.5" /> {s.unit_count} unit{s.unit_count === 1 ? "" : "s"}
          </span>
          <span className="inline-flex items-center gap-1">
            <FileText className="size-3.5" /> {s.material_count} material{s.material_count === 1 ? "" : "s"}
          </span>
          {s.revision_due > 0 && (
            <span className="inline-flex items-center gap-1 text-amber">
              <RotateCcw className="size-3.5" /> {s.revision_due} to revise
            </span>
          )}
        </div>

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
          <ExamChip exam={s.next_exam} />
          {!s.next_exam && <span className="text-xs text-muted-foreground">No exam scheduled</span>}
          {structured ? (
            <Button size="sm" variant="secondary" asChild>
              <Link to={`/app/subjects/${s.id}`}>Open</Link>
            </Button>
          ) : (
            <Button size="sm" asChild>
              <Link to={`/app/subjects/${s.id}/syllabus`}>
                <ScrollText /> Add syllabus
              </Link>
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}
