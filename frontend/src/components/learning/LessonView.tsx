import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, FileText, Lightbulb, RefreshCw, Sparkles } from "lucide-react";

import { Markdown } from "@/components/study/Markdown";
import { MaterialUploader } from "@/components/study/Materials";
import { GroundingNote } from "@/components/study/Status";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, InlineLoader, Skeleton } from "@/components/ui/Feedback";
import { toast } from "@/components/ui/Toast";
import { Segmented } from "@/components/ui/Toggles";
import {
  errorMessage,
  get,
  LESSON_LEVELS,
  post,
  type Lesson,
  type LessonLevel,
  type LessonSection,
  type SavedNote,
  type TutorIntent,
} from "@/lib/api";
import { keys } from "@/lib/queries";
import { cn, timeAgo } from "@/lib/utils";

export function sectionMarkdown(s: LessonSection) {
  const parts: string[] = [];
  if (s.body) parts.push(s.body);
  if (s.items?.length) parts.push(s.items.map((it, i) => (s.kind === "steps" ? `${i + 1}. ${it}` : `- ${it}`)).join("\n"));
  return parts.join("\n\n");
}

const ORIGIN: Record<LessonSection["origin"], { label: string; className: string }> = {
  notes: { label: "From your notes", className: "bg-success/12 text-success" },
  supplementary: { label: "Beyond your notes", className: "bg-amber-soft text-amber" },
  syllabus: { label: "Based on your syllabus", className: "bg-muted text-muted-foreground" },
};

export function useLesson(topicId: number, level: LessonLevel) {
  return useQuery({
    queryKey: keys.lesson(topicId, level),
    queryFn: () => get<Lesson>(`/topics/${topicId}/lesson`, { level }),
    staleTime: 5 * 60_000,
  });
}

export function LessonView({
  topicId,
  level,
  onLevel,
  onAskTutor,
}: {
  topicId: number;
  level: LessonLevel;
  onLevel: (l: LessonLevel) => void;
  onAskTutor: (message: string, intent: TutorIntent) => void;
}) {
  const qc = useQueryClient();
  const lesson = useLesson(topicId, level);

  const regenerate = useMutation({
    mutationFn: () => get<Lesson>(`/topics/${topicId}/lesson`, { level, refresh: true }),
    onSuccess: (l) => {
      qc.setQueryData(keys.lesson(topicId, level), l);
      toast.success("Lesson rebuilt from your current notes");
    },
    onError: (e) => toast.error("Couldn't rebuild the lesson", { description: errorMessage(e) }),
  });

  const save = useMutation({
    mutationFn: (s: LessonSection) =>
      post<SavedNote>(`/topics/${topicId}/saved`, { title: s.title, content: sectionMarkdown(s) || s.title }),
    onSuccess: (n) => {
      toast.success("Saved", { description: `"${n.title}" is in your Saved tab.` });
      void qc.invalidateQueries({ queryKey: keys.saved(topicId) });
      void qc.invalidateQueries({ queryKey: keys.topic(topicId) });
    },
    onError: (e) => toast.error("Couldn't save", { description: errorMessage(e) }),
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Segmented<LessonLevel> label="Explanation level" size="sm" value={level} onChange={onLevel} options={LESSON_LEVELS} />
        {lesson.data && lesson.data.grounding !== "none" && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>{lesson.data.cached ? "Saved lesson" : "Generated"} · {timeAgo(lesson.data.generated_at)}</span>
            <Button variant="ghost" size="sm" onClick={() => regenerate.mutate()} loading={regenerate.isPending}>
              {!regenerate.isPending && <RefreshCw />} Regenerate
            </Button>
          </div>
        )}
      </div>

      {lesson.isPending && (
        <div className="space-y-4" role="status" aria-label="Preparing the lesson">
          <InlineLoader label="Preparing the lesson from your notes…" />
          <Skeleton className="h-24" />
          <Skeleton className="h-40" />
        </div>
      )}
      {lesson.isError && <ErrorState error={lesson.error} title="Couldn't load the lesson" onRetry={() => lesson.refetch()} />}

      {lesson.data && lesson.data.grounding === "none" && (
        <div className="space-y-4">
          <EmptyState
            icon={<FileText />}
            title="No notes to teach from yet"
            description={
              lesson.data.notice ??
              "Upload notes for this topic (or its unit) and the lesson will be built from them."
            }
          />
          <MaterialUploader scope={{ topicId }} label="this topic" compact />
        </div>
      )}

      {lesson.data && lesson.data.grounding !== "none" && (
        <article className="space-y-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <GroundingNote grounding={lesson.data.grounding} generator={lesson.data.generator} />
            {lesson.data.generator === "extractive" && (
              <span className="text-xs text-muted-foreground">Offline mode: sentences are arranged from your notes, nothing is invented.</span>
            )}
          </div>
          {lesson.data.notice && (
            <p className="rounded-lg border border-border bg-amber-soft px-3 py-2 text-sm text-amber">{lesson.data.notice}</p>
          )}

          {lesson.data.sections.map((s) => (
            <section key={s.key} className="surface rounded-xl px-5 py-4" aria-labelledby={`sec-${s.key}`}>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <h3 id={`sec-${s.key}`} className="text-[15px] font-semibold">{s.title}</h3>
                  <span className={cn("rounded-md px-1.5 py-0.5 text-[11px] font-medium", ORIGIN[s.origin].className)}>
                    {ORIGIN[s.origin].label}
                  </span>
                </div>
                <div className="flex items-center gap-1">
                  <Button variant="ghost" size="sm" onClick={() => onAskTutor(`Explain "${s.title}" of this topic more simply.`, "simplify")}>
                    <Lightbulb /> <span className="hidden sm:inline">Simpler</span>
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onAskTutor(`Give me an example for "${s.title}".`, "example")}>
                    <Sparkles /> <span className="hidden sm:inline">Example</span>
                  </Button>
                  <Button variant="ghost" size="sm" aria-label={`Save ${s.title}`} onClick={() => save.mutate(s)} disabled={save.isPending}>
                    <Bookmark /> <span className="hidden sm:inline">Save</span>
                  </Button>
                </div>
              </div>
              <div className="max-w-[70ch]">
                {s.body && <Markdown text={s.body} />}
                {s.items && s.items.length > 0 && (
                  <Markdown
                    className={s.body ? "mt-3" : undefined}
                    text={s.items.map((it, i) => (s.kind === "steps" ? `${i + 1}. ${it}` : `- ${it}`)).join("\n")}
                  />
                )}
                {s.note && <p className="mt-2 text-xs text-muted-foreground">{s.note}</p>}
              </div>
            </section>
          ))}

          {lesson.data.sources.length > 0 && (
            <div className="text-xs text-muted-foreground">
              <span className="font-medium text-foreground">Sources: </span>
              {lesson.data.sources.map((src, i) => (
                <span key={i}>
                  {i > 0 && " · "}
                  <a href={`/api/materials/${src.doc_id}/file`} target="_blank" rel="noreferrer" className="hover:underline">
                    {src.doc_name}
                    {src.page ? `, p.${src.page}` : ""}
                  </a>
                </span>
              ))}
            </div>
          )}
        </article>
      )}
    </div>
  );
}
