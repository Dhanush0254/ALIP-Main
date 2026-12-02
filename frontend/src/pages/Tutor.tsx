import { useQuery } from "@tanstack/react-query";
import { BookOpen, CalendarDays } from "lucide-react";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";

import { TutorPanel } from "@/components/study/TutorPanel";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { Select } from "@/components/ui/Select";
import { get, type SemesterDetail, type SubjectDetail, type TutorContext } from "@/lib/api";
import { keys } from "@/lib/queries";

const ALL = "all";

export default function Tutor() {
  const [params, setParams] = useSearchParams();
  const subjectId = Number(params.get("subject")) || undefined;
  const unitId = Number(params.get("unit")) || undefined;
  const topicId = Number(params.get("topic")) || undefined;

  const semester = useQuery({ queryKey: keys.currentSemester, queryFn: () => get<SemesterDetail | null>("/semesters/current") });
  const subject = useQuery({
    queryKey: keys.subject(subjectId ?? 0),
    queryFn: () => get<SubjectDetail>(`/subjects/${subjectId}`),
    enabled: !!subjectId,
  });

  const unit = subject.data?.units.find((u) => u.id === unitId);
  const topic = unit?.topics.find((t) => t.id === topicId);

  const context: TutorContext = useMemo(() => {
    if (topicId && topic) return { topicId };
    if (unitId && unit) return { unitId };
    if (subjectId) return { subjectId };
    return {};
  }, [topicId, unitId, subjectId, topic, unit]);

  const label = topic
    ? `${topic.title} · ${subject.data?.name}`
    : unit
      ? `${unit.title} · ${subject.data?.name}`
      : subject.data
        ? subject.data.name
        : semester.data
          ? `all subjects in ${semester.data.name}`
          : undefined;

  function choose(next: { subject?: number; unit?: number; topic?: number }) {
    const p = new URLSearchParams();
    if (next.subject) p.set("subject", String(next.subject));
    if (next.unit) p.set("unit", String(next.unit));
    if (next.topic) p.set("topic", String(next.topic));
    setParams(p, { replace: true });
  }

  if (semester.isPending) return <Skeleton className="h-96" />;
  if (semester.isError) return <ErrorState error={semester.error} onRetry={() => semester.refetch()} />;
  if (!semester.data)
    return (
      <EmptyState
        icon={<CalendarDays />}
        title="Set up your semester first"
        description="The tutor answers from the notes you organise under your subjects, units and topics."
        action={<Button asChild><Link to="/app/setup">Start setup</Link></Button>}
      />
    );

  const subjects = semester.data.subjects;
  const ready = !subjectId || subject.isSuccess;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Ask Tutor"
        description="Answers come from your own uploaded notes first. Anything beyond them is labelled “Beyond your notes”, and the sources are shown."
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground" id="tutor-subject">Subject</label>
          <Select
            aria-label="Subject"
            value={subjectId ? String(subjectId) : ALL}
            onValueChange={(v) => choose(v === ALL ? {} : { subject: Number(v) })}
            options={[{ value: ALL, label: "Whole semester" }, ...subjects.map((s) => ({ value: String(s.id), label: s.name }))]}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">Unit</label>
          <Select
            aria-label="Unit"
            disabled={!subject.data || subject.data.units.length === 0}
            value={unitId ? String(unitId) : ALL}
            onValueChange={(v) => choose(v === ALL ? { subject: subjectId } : { subject: subjectId, unit: Number(v) })}
            options={[
              { value: ALL, label: "All units" },
              ...(subject.data?.units ?? []).map((u, i) => ({ value: String(u.id), label: `Unit ${i + 1}: ${u.title}` })),
            ]}
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">Topic</label>
          <Select
            aria-label="Topic"
            disabled={!unit || unit.topics.length === 0}
            value={topicId ? String(topicId) : ALL}
            onValueChange={(v) =>
              choose(v === ALL ? { subject: subjectId, unit: unitId } : { subject: subjectId, unit: unitId, topic: Number(v) })
            }
            options={[{ value: ALL, label: "All topics" }, ...(unit?.topics ?? []).map((t) => ({ value: String(t.id), label: t.title }))]}
          />
        </div>
      </div>

      {subjects.length === 0 && (
        <p className="text-sm text-muted-foreground">
          You have no subjects yet. <Link to="/app/subjects" className="text-violet-ink underline">Add your subjects</Link> and upload notes so the tutor has something to work from.
        </p>
      )}
      {topic && (
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <BookOpen className="size-4" /> Want the full lesson?{" "}
          <Link to={`/app/topics/${topic.id}`} className="text-violet-ink underline">Open the topic page</Link>
        </p>
      )}

      {subject.isError ? (
        <ErrorState error={subject.error} onRetry={() => subject.refetch()} />
      ) : ready ? (
        <div className="surface overflow-hidden rounded-xl">
          <TutorPanel
            key={JSON.stringify(context)}
            context={context}
            contextLabel={label}
            className="h-[calc(100dvh-20rem)] min-h-[420px]"
          />
        </div>
      ) : (
        <Skeleton className="h-96" />
      )}
    </div>
  );
}
