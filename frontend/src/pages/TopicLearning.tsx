import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Bookmark,
  CalendarClock,
  Check,
  ChevronRight,
  Clock,
  FileText,
  HelpCircle,
  ListChecks,
  MessageSquareText,
  Target,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";

import { LessonView, useLesson } from "@/components/learning/LessonView";
import { PracticePanel } from "@/components/learning/PracticePanel";
import { SavedList } from "@/components/learning/SavedList";
import { MaterialList, MaterialUploader } from "@/components/study/Materials";
import { StatusMenu } from "@/components/study/Status";
import { TutorPanel } from "@/components/study/TutorPanel";
import { useBreadcrumb } from "@/components/ui/AppShell";
import { Button } from "@/components/ui/Button";
import { ErrorState, Skeleton } from "@/components/ui/Feedback";
import { TabPanel, Tabs } from "@/components/ui/Navigation";
import { Drawer } from "@/components/ui/Overlay";
import { toast } from "@/components/ui/Toast";
import {
  errorMessage,
  get,
  localToday,
  post,
  type LessonLevel,
  type TopicDetail,
  type TopicProgress,
  type TopicStatus,
  type TutorIntent,
} from "@/lib/api";
import { formatMinutes, invalidateLearning, useStudySession } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { formatDate } from "@/lib/utils";

function useIsDesktop() {
  const query = "(min-width: 1280px)";
  const [match, setMatch] = useState(() => typeof window !== "undefined" && window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const on = () => setMatch(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return match;
}

export default function TopicLearning() {
  const topicId = Number(useParams().topicId);
  const qc = useQueryClient();
  const isDesktop = useIsDesktop();
  const [tab, setTab] = useState("learn");
  const [level, setLevel] = useState<LessonLevel>("standard");
  const [tutorOpen, setTutorOpen] = useState(false);
  const [seed, setSeed] = useState<{ message: string; intent: TutorIntent; nonce: number } | null>(null);

  const topic = useQuery({
    queryKey: keys.topic(topicId),
    queryFn: () => get<TopicDetail>(`/topics/${topicId}`, { date: localToday() }),
    enabled: Number.isFinite(topicId),
  });
  const lesson = useLesson(topicId, level);
  useBreadcrumb(topic.data?.title);

  // record the visit once per topic (not-started -> learning; never auto "understood")
  const opened = useRef<number | null>(null);
  useEffect(() => {
    if (!topic.data || opened.current === topicId) return;
    opened.current = topicId;
    void post<TopicProgress>(`/topics/${topicId}/open`, undefined, { date: localToday() })
      .then((p) => {
        qc.setQueryData<TopicDetail>(keys.topic(topicId), (old) => (old ? { ...old, progress: p } : old));
        if (topic.data?.progress.status === "not_started") invalidateLearning(qc);
      })
      .catch(() => undefined);
  }, [topic.data, topicId, qc]);

  // real study time while this page is visible
  const elapsed = useStudySession({ topicId: topic.data ? topicId : undefined, kind: "learn" });
  const elapsedRef = useRef(elapsed);
  elapsedRef.current = elapsed;
  const [minutes, setMinutes] = useState(0);
  useEffect(() => {
    setMinutes(0);
    const t = window.setInterval(() => setMinutes(Math.floor(elapsedRef.current() / 60)), 15_000);
    return () => window.clearInterval(t);
  }, [topicId]);

  useEffect(() => {
    setSeed(null);
    setTab("learn");
  }, [topicId]);

  const setStatus = useMutation({
    mutationFn: (status: TopicStatus) => post<TopicProgress>(`/topics/${topicId}/status`, { status }, { date: localToday() }),
    onSuccess: (p) => {
      qc.setQueryData<TopicDetail>(keys.topic(topicId), (old) => (old ? { ...old, progress: p } : old));
      invalidateLearning(qc);
      if (p.status === "understood")
        toast.success("Marked as understood", {
          description: p.revision ? `First revision scheduled for ${formatDate(p.revision.due_date)}.` : undefined,
        });
      else toast("Marked as confusing", { description: "It will be prioritised in your plan and revision list. Ask the tutor about the part that's unclear." });
    },
    onError: (e) => toast.error("Couldn't update the status", { description: errorMessage(e) }),
  });

  const askTutor = useCallback(
    (message: string, intent: TutorIntent) => {
      setSeed({ message, intent, nonce: Date.now() });
      if (!isDesktop) setTutorOpen(true);
    },
    [isDesktop],
  );

  if (topic.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-6 w-1/3" />
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-64" />
      </div>
    );
  if (topic.isError) return <ErrorState error={topic.error} title="Couldn't open this topic" onRetry={() => topic.refetch()} />;

  const t = topic.data;
  const p = t.progress;
  const label = `${t.title} · ${t.subject.name}`;
  const practicePct = p.assessment_total ? Math.round((100 * p.assessment_correct) / p.assessment_total) : null;
  const estimate = t.est_minutes ?? lesson.data?.est_minutes ?? null;

  const tutor = (
    <TutorPanel
      context={{ topicId }}
      contextLabel={label}
      seed={seed}
      onSeedConsumed={() => setSeed(null)}
      className={isDesktop ? "h-[calc(100dvh-7rem)]" : "h-full"}
    />
  );

  return (
    <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_360px] xl:gap-6">
      <div className="min-w-0 space-y-6">
        {/* ------------------------------------------------ header */}
        <header className="space-y-3">
          <nav aria-label="Topic context" className="flex flex-wrap items-center gap-1 text-xs text-muted-foreground">
            <Link to={`/app/subjects/${t.subject.id}`} className="hover:text-foreground hover:underline">{t.subject.name}</Link>
            <ChevronRight className="size-3" />
            <Link to={`/app/units/${t.unit.id}`} className="hover:text-foreground hover:underline">
              Unit {t.unit.number}: {t.unit.title}
            </Link>
          </nav>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{t.title}</h1>
            <div className="flex shrink-0 items-center gap-2">
              <StatusMenu
                topicId={topicId}
                status={p.status}
                size="md"
                onChanged={(np) => qc.setQueryData<TopicDetail>(keys.topic(topicId), (old) => (old ? { ...old, progress: np } : old))}
              />
              {!isDesktop && (
                <Button variant="secondary" size="sm" onClick={() => setTutorOpen(true)}>
                  <MessageSquareText /> Tutor
                </Button>
              )}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {estimate && (
              <span className="inline-flex items-center gap-1"><Clock className="size-3.5" /> About {formatMinutes(estimate)} (estimate)</span>
            )}
            <span className="inline-flex items-center gap-1" aria-live="off">
              <BookOpen className="size-3.5" /> Studying now{minutes > 0 ? ` · ${minutes} min` : ""}
            </span>
            {p.revision && (
              <span className="inline-flex items-center gap-1" title={p.revision.reason}>
                <CalendarClock className="size-3.5" /> Next revision {formatDate(p.revision.due_date)}
              </span>
            )}
          </div>
          {p.status_reason && p.status !== "not_started" && (
            <p className="text-xs text-muted-foreground">Status: {p.status_reason}</p>
          )}
          {t.subtopics.length > 0 && (
            <ul className="flex flex-wrap gap-1.5" aria-label="Subtopics">
              {t.subtopics.map((s) => (
                <li key={s.id} className="rounded-md border border-border bg-surface px-2 py-0.5 text-xs">{s.title}</li>
              ))}
            </ul>
          )}
        </header>

        {/* ---------------------------------------------- overview */}
        <section className="surface grid gap-4 rounded-xl px-5 py-4 sm:grid-cols-[minmax(0,1fr)_auto]" aria-label="Topic overview">
          <div className="min-w-0">
            <h2 className="mb-2 flex items-center gap-1.5 text-sm font-semibold"><Target className="size-4 text-violet-ink" /> Learning objectives</h2>
            {lesson.data ? (
              <ul className="list-disc space-y-1 pl-5 text-sm">
                {lesson.data.objectives.map((o, i) => <li key={i}>{o}</li>)}
              </ul>
            ) : (
              <Skeleton className="h-16" />
            )}
            {t.description && <p className="mt-3 text-sm text-muted-foreground">{t.description}</p>}
          </div>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:min-w-[220px]">
            <Stat label="Time studied" value={formatMinutes(Math.round(p.time_spent_sec / 60))} />
            <Stat label="Explanations read" value={String(p.explanations_viewed)} />
            <Stat label="Doubts asked" value={String(p.doubts_asked)} />
            <Stat label="Practice score" value={practicePct === null ? "Not yet" : `${practicePct}%`} />
          </dl>
        </section>

        {/* ------------------------------------------------- tabs */}
        <Tabs
          value={tab}
          onValueChange={setTab}
          tabs={[
            { value: "learn", label: "Learn", icon: <BookOpen /> },
            { value: "notes", label: "Notes", icon: <FileText />, count: t.material_count || undefined },
            { value: "practice", label: "Practice", icon: <ListChecks /> },
            { value: "saved", label: "Saved", icon: <Bookmark />, count: t.saved_count || undefined },
          ]}
        >
          <TabPanel value="learn">
            <LessonView topicId={topicId} level={level} onLevel={setLevel} onAskTutor={askTutor} />
            {/* interaction bar */}
            <div className="sticky bottom-16 z-10 mt-6 flex flex-wrap items-center gap-2 rounded-xl border border-border bg-surface px-4 py-3 shadow-[var(--shadow-md)] lg:bottom-4">
              <span className="mr-auto text-sm text-muted-foreground">How did this go?</span>
              <Button
                size="sm"
                onClick={() => setStatus.mutate("understood")}
                disabled={setStatus.isPending || p.status === "understood"}
              >
                <Check /> I understand this
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setStatus.mutate("confused")}
                disabled={setStatus.isPending || p.status === "confused"}
              >
                <HelpCircle /> This is confusing
              </Button>
              {t.next_topic && (
                <Button asChild variant="ghost" size="sm">
                  <Link to={`/app/topics/${t.next_topic.id}`}>Next topic <ArrowRight /></Link>
                </Button>
              )}
            </div>
          </TabPanel>
          <TabPanel value="notes" className="space-y-4">
            <MaterialUploader scope={{ topicId }} label="this topic" compact />
            <p className="text-xs text-muted-foreground">
              Lessons for this topic also draw on {t.unit_material_count} unit-level and {t.subject_material_count} subject-wide
              material{t.subject_material_count === 1 ? "" : "s"} when they mention it.
            </p>
            <MaterialList scope={{ topicId }} showContext={false} emptyHint="Upload notes, slides or photos of handwritten pages for this topic." />
          </TabPanel>
          <TabPanel value="practice">
            <PracticePanel topicId={topicId} />
          </TabPanel>
          <TabPanel value="saved">
            <SavedList topicId={topicId} />
          </TabPanel>
        </Tabs>

        {/* ------------------------------------------ prev / next */}
        <nav aria-label="Topic navigation" className="flex items-center justify-between gap-3 border-t border-border pt-4">
          {t.prev_topic ? (
            <Link to={`/app/topics/${t.prev_topic.id}`} className="inline-flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
              <ArrowLeft className="size-4 shrink-0" /> <span className="truncate">{t.prev_topic.title}</span>
            </Link>
          ) : <span />}
          {t.next_topic ? (
            <Link to={`/app/topics/${t.next_topic.id}`} className="inline-flex min-w-0 items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
              <span className="truncate">{t.next_topic.title}</span> <ArrowRight className="size-4 shrink-0" />
            </Link>
          ) : <span />}
        </nav>
      </div>

      {isDesktop ? (
        <aside className="surface sticky top-20 self-start overflow-hidden rounded-xl">{tutor}</aside>
      ) : (
        <Drawer
          open={tutorOpen}
          onOpenChange={(o) => {
            setTutorOpen(o);
            if (!o) setSeed(null);
          }}
          title="Tutor"
          description={`Focused on ${label}`}
          bodyClassName="p-0"
        >
          {tutor}
        </Drawer>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value}</dd>
    </div>
  );
}
