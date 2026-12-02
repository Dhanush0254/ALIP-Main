import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Eraser, FileText, Send } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { Markdown } from "@/components/study/Markdown";
import { GroundingNote } from "@/components/study/Status";
import { Button, IconButton } from "@/components/ui/Button";
import { InlineLoader } from "@/components/ui/Feedback";
import { ConfirmModal } from "@/components/ui/Overlay";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, get, post, type TutorContext, type TutorIntent, type TutorMessage } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn } from "@/lib/utils";

const QUICK: { intent: TutorIntent; label: string; prompt: string; topicOnly?: boolean }[] = [
  { intent: "simplify", label: "Simplify", prompt: "Explain this more simply.", topicOnly: true },
  { intent: "example", label: "Give an example", prompt: "Give me an example.", topicOnly: true },
  { intent: "steps", label: "Step by step", prompt: "Explain it step by step.", topicOnly: true },
  { intent: "summary", label: "Summarise", prompt: "Summarise this topic." },
  { intent: "questions", label: "Important questions", prompt: "What are the important exam questions?" },
  { intent: "exam", label: "Exam answer", prompt: "How should I write about this in an exam?", topicOnly: true },
];

function params(ctx: TutorContext) {
  return { topic_id: ctx.topicId, unit_id: ctx.unitId, subject_id: ctx.subjectId };
}

/**
 * Context-aware tutor. The academic context (topic / unit / subject) travels with every question, so the student
 * never has to restate what they are studying. Each context keeps its own conversation.
 */
export function TutorPanel({
  context,
  contextLabel,
  className,
  compact = false,
  seed,
  onSeedConsumed,
}: {
  context: TutorContext;
  /** e.g. "Normalization · DBMS" - shown so the student knows what the tutor is focused on */
  contextLabel?: string;
  className?: string;
  compact?: boolean;
  /** Optional message to send immediately (e.g. "Explain X more simply" from a lesson section). */
  seed?: { message: string; intent: TutorIntent; nonce: number } | null;
  /** Called once the seeded message has been sent, so the parent can clear it. */
  onSeedConsumed?: () => void;
}) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const listRef = useRef<HTMLDivElement>(null);
  const historyKey = keys.tutor(params(context));
  const history = useQuery({ queryKey: historyKey, queryFn: () => get<TutorMessage[]>("/tutor/history", params(context)) });

  const ask = useMutation({
    mutationFn: (v: { message: string; intent: TutorIntent }) => post<TutorMessage>("/tutor/ask", { ...v, ...params(context) }),
    onMutate: (v) => {
      const optimistic: TutorMessage = {
        id: -Date.now(), role: "user", intent: v.intent, content: v.message, sources: [], grounding: "", generator: "",
        created_at: new Date().toISOString(),
      };
      qc.setQueryData<TutorMessage[]>(historyKey, (old) => [...(old ?? []), optimistic]);
    },
    onSuccess: (msg) => {
      qc.setQueryData<TutorMessage[]>(historyKey, (old) => [...(old ?? []), msg]);
      if (context.topicId) void qc.invalidateQueries({ queryKey: keys.topic(context.topicId) });
    },
    onError: (e) => {
      void qc.invalidateQueries({ queryKey: historyKey });
      toast.error("The tutor couldn't answer", { description: errorMessage(e) });
    },
    onSettled: () => invalidateLearning(qc),
  });

  const clear = useMutation({
    mutationFn: () => del("/tutor/history", params(context)),
    onSuccess: () => qc.setQueryData(historyKey, []),
  });

  const lastSeed = useRef<number | null>(null);
  useEffect(() => {
    if (seed && seed.nonce !== lastSeed.current) {
      lastSeed.current = seed.nonce;
      ask.mutate({ message: seed.message, intent: seed.intent });
      onSeedConsumed?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [history.data?.length, ask.isPending]);

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const m = text.trim();
    if (!m || ask.isPending) return;
    setText("");
    ask.mutate({ message: m, intent: "ask" });
  }
  function onKey(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  const messages = history.data ?? [];
  const quick = QUICK.filter((q) => !q.topicOnly || context.topicId);

  return (
    <section className={cn("flex min-h-0 flex-col", className)} aria-label="AI tutor">
      <div className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="min-w-0">
          <h2 className="text-sm font-semibold">Tutor</h2>
          {contextLabel && <p className="truncate text-xs text-muted-foreground">Focused on {contextLabel}</p>}
        </div>
        {messages.length > 0 && (
          <ConfirmModal
            trigger={<IconButton label="Clear conversation" size="icon-sm"><Eraser /></IconButton>}
            title="Clear this conversation?"
            description="The questions and answers for this context will be deleted."
            confirmLabel="Clear"
            onConfirm={() => clear.mutateAsync()}
          />
        )}
      </div>

      <div ref={listRef} className={cn("scrollbar-thin flex-1 space-y-4 overflow-y-auto px-4 py-4", compact ? "max-h-[420px]" : "min-h-[240px]")}>
        {history.isPending && <InlineLoader label="Loading conversation…" />}
        {history.isSuccess && messages.length === 0 && (
          <div className="space-y-2 text-sm text-muted-foreground">
            <p>Ask anything about {contextLabel ?? "your studies"}. Answers come from your uploaded notes first; anything beyond them is labelled.</p>
          </div>
        )}
        {messages.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="ml-8 rounded-lg bg-primary-soft px-3 py-2 text-sm text-foreground">
              {m.content}
            </div>
          ) : (
            <div key={m.id} className="space-y-2">
              <Markdown text={m.content} className="text-[14px]" />
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <GroundingNote grounding={m.grounding} generator={m.generator} />
                {m.widened && <span className="text-xs text-amber">Found in another subject's notes</span>}
              </div>
              {m.sources.length > 0 && (
                <ul className="flex flex-wrap gap-1.5">
                  {m.sources.map((s, i) => (
                    <li key={i} className="inline-flex items-center gap-1 rounded-md bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                      <FileText className="size-3" />
                      {s.doc_name}
                      {s.page ? `, p.${s.page}` : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ),
        )}
        {ask.isPending && <InlineLoader label="Thinking…" />}
      </div>

      <div className="space-y-2 border-t border-border p-3">
        <div className="no-scrollbar flex gap-1.5 overflow-x-auto">
          {quick.map((q) => (
            <button
              key={q.intent}
              type="button"
              disabled={ask.isPending}
              onClick={() => ask.mutate({ message: q.prompt, intent: q.intent })}
              className="shrink-0 rounded-md border border-border bg-surface px-2 py-1 text-xs text-muted-foreground transition-colors hover:border-[var(--line-strong)] hover:text-foreground disabled:opacity-50"
            >
              {q.label}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex items-end gap-2">
          <label className="sr-only" htmlFor="tutor-input">Ask the tutor</label>
          <textarea
            id="tutor-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKey}
            rows={2}
            maxLength={2000}
            placeholder="Ask a doubt…"
            className="field min-h-[44px] flex-1 resize-none px-3 py-2 text-sm outline-none"
          />
          <Button type="submit" size="icon" aria-label="Send" disabled={!text.trim()} loading={ask.isPending}>
            {!ask.isPending && <Send />}
          </Button>
        </form>
        <p className="flex items-center gap-1 text-[11px] text-muted-foreground">
          <BookOpen className="size-3" /> Enter to send · Shift+Enter for a new line
        </p>
      </div>
    </section>
  );
}
