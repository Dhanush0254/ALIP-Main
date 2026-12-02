import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ChevronLeft, ChevronRight, RefreshCw, Shuffle, XCircle } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { Markdown } from "@/components/study/Markdown";
import { GroundingNote } from "@/components/study/Status";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, InlineLoader, Skeleton } from "@/components/ui/Feedback";
import { toast } from "@/components/ui/Toast";
import { Segmented } from "@/components/ui/Toggles";
import {
  errorMessage,
  get,
  localToday,
  post,
  type ConceptsResource,
  type FlashcardsResource,
  type McqResource,
  type PracticeResult,
  type ResourceKind,
  type ResourceMap,
  type RevisionNotesResource,
  type ShortAnswerResource,
  type SummaryResource,
  type TopicDetail,
} from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { ClipboardList } from "lucide-react";

const KINDS: { value: ResourceKind; label: string }[] = [
  { value: "flashcards", label: "Flashcards" },
  { value: "mcq", label: "Quiz" },
  { value: "short_answer", label: "Short answers" },
  { value: "key_concepts", label: "Key concepts" },
  { value: "summary", label: "Summary" },
  { value: "revision_notes", label: "Revision notes" },
];

export function PracticePanel({ topicId }: { topicId: number }) {
  const qc = useQueryClient();
  const [kind, setKind] = useState<ResourceKind>("flashcards");
  const res = useQuery({
    queryKey: keys.resource(topicId, kind),
    queryFn: () => get<ResourceMap[typeof kind]>(`/topics/${topicId}/resources/${kind}`),
    staleTime: 5 * 60_000,
  });
  const regen = useMutation({
    mutationFn: () => get<ResourceMap[typeof kind]>(`/topics/${topicId}/resources/${kind}`, { refresh: true }),
    onSuccess: (d) => {
      qc.setQueryData(keys.resource(topicId, kind), d);
      toast.success("Regenerated from your current notes");
    },
    onError: (e) => toast.error("Couldn't regenerate", { description: errorMessage(e) }),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Segmented<ResourceKind> label="Practice resource" size="sm" value={kind} onChange={setKind} options={KINDS} />
        {res.data && !res.data.empty && (
          <Button variant="ghost" size="sm" onClick={() => regen.mutate()} loading={regen.isPending}>
            {!regen.isPending && <RefreshCw />} Regenerate
          </Button>
        )}
      </div>
      {res.isPending && (
        <div className="space-y-3">
          <InlineLoader label="Preparing from your notes…" />
          <Skeleton className="h-40" />
        </div>
      )}
      {res.isError && <ErrorState error={res.error} onRetry={() => res.refetch()} />}
      {res.data && res.data.empty && (
        <EmptyState icon={<ClipboardList />} title="Nothing to practise yet" description={res.data.notice ?? "Upload notes for this topic first."} />
      )}
      {res.data && !res.data.empty && (
        <div className="space-y-4">
          <GroundingNote grounding={res.data.grounding} generator={res.data.generator} />
          {kind === "flashcards" && <Flashcards data={res.data as FlashcardsResource} />}
          {kind === "mcq" && <McqQuiz key={(res.data as McqResource).generated_at} topicId={topicId} data={res.data as McqResource} />}
          {kind === "short_answer" && <ShortAnswers data={res.data as ShortAnswerResource} />}
          {kind === "key_concepts" && <Concepts data={res.data as ConceptsResource} />}
          {kind === "summary" && <Summary data={res.data as SummaryResource} />}
          {kind === "revision_notes" && (
            <div className="surface max-w-[75ch] rounded-xl px-5 py-4">
              <Markdown text={(res.data as RevisionNotesResource).notes} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Flashcards({ data }: { data: FlashcardsResource }) {
  const [order, setOrder] = useState(() => data.cards.map((_, i) => i));
  const [i, setI] = useState(0);
  const [flipped, setFlipped] = useState(false);
  useEffect(() => {
    setOrder(data.cards.map((_, k) => k));
    setI(0);
    setFlipped(false);
  }, [data]);
  if (!data.cards.length) return <EmptyState icon={<ClipboardList />} title="No flashcards" description="Your notes don't have enough definitions yet." />;
  const card = data.cards[order[i]] ?? data.cards[0];
  const go = (d: number) => {
    setI((v) => (v + d + order.length) % order.length);
    setFlipped(false);
  };
  return (
    <div className="mx-auto max-w-xl space-y-3">
      <button
        type="button"
        aria-pressed={flipped}
        aria-label={flipped ? "Showing answer. Press to show the question" : "Showing question. Press to reveal the answer"}
        onClick={() => setFlipped((f) => !f)}
        onKeyDown={(e) => {
          if (e.key === "ArrowRight") go(1);
          if (e.key === "ArrowLeft") go(-1);
        }}
        className={cn(
          "surface flex min-h-[200px] w-full flex-col items-center justify-center gap-2 rounded-xl px-6 py-8 text-center transition-colors",
          flipped ? "bg-primary-soft" : "hover:border-[var(--line-strong)]",
        )}
      >
        <span className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{flipped ? "Answer" : "Question"}</span>
        <span aria-live="polite" className={cn("max-w-[60ch]", flipped ? "text-sm leading-relaxed" : "text-base font-medium")}>
          {flipped ? card.back : card.front}
        </span>
        {!flipped && <span className="text-xs text-muted-foreground">Click or press Enter to reveal</span>}
      </button>
      <div className="flex items-center justify-between">
        <Button variant="secondary" size="sm" onClick={() => go(-1)} aria-label="Previous card"><ChevronLeft /> Prev</Button>
        <span className="text-xs text-muted-foreground">{i + 1} / {order.length}</span>
        <div className="flex gap-2">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setOrder((o) => [...o].sort(() => Math.random() - 0.5));
              setI(0);
              setFlipped(false);
            }}
          >
            <Shuffle /> Shuffle
          </Button>
          <Button variant="secondary" size="sm" onClick={() => go(1)} aria-label="Next card">Next <ChevronRight /></Button>
        </div>
      </div>
    </div>
  );
}

function McqQuiz({ topicId, data }: { topicId: number; data: McqResource }) {
  const qc = useQueryClient();
  const [answers, setAnswers] = useState<(number | null)[]>(() => data.questions.map(() => null));
  const [result, setResult] = useState<PracticeResult | null>(null);
  const submit = useMutation({
    mutationFn: () => post<PracticeResult>(`/topics/${topicId}/practice/submit`, { answers }, { date: localToday() }),
    onSuccess: (r) => {
      setResult(r);
      qc.setQueryData<TopicDetail>(keys.topic(topicId), (old) => (old ? { ...old, progress: r.progress } : old));
      invalidateLearning(qc);
      if (r.note) toast.info(r.note);
    },
    onError: (e) => toast.error("Couldn't grade the quiz", { description: errorMessage(e) }),
  });
  if (!data.questions.length) return <EmptyState icon={<ClipboardList />} title="No questions" description="Your notes don't have enough material for a quiz yet." />;
  const answered = answers.filter((a) => a !== null).length;

  return (
    <div className="max-w-[75ch] space-y-4">
      {result && (
        <div className="surface flex flex-wrap items-center justify-between gap-3 rounded-xl px-5 py-4" role="status">
          <div>
            <p className="text-lg font-semibold">{result.correct} / {result.total} correct ({result.score_pct}%)</p>
            {result.note && <p className="text-sm text-amber">{result.note}</p>}
          </div>
          <Button variant="secondary" size="sm" onClick={() => { setResult(null); setAnswers(data.questions.map(() => null)); }}>
            Try again
          </Button>
        </div>
      )}
      <ol className="space-y-4">
        {data.questions.map((q, qi) => {
          const r = result?.results[qi];
          return (
            <li key={qi} className="surface rounded-xl px-5 py-4">
              <p className="mb-3 text-sm font-medium">{qi + 1}. {q.question}</p>
              <div role="radiogroup" aria-label={`Question ${qi + 1}`} className="grid gap-2 sm:grid-cols-2">
                {q.options.map((opt, oi) => {
                  const chosen = answers[qi] === oi;
                  const correct = r && r.answer_index === oi;
                  const wrongPick = r && chosen && !r.is_correct;
                  return (
                    <button
                      key={oi}
                      type="button"
                      role="radio"
                      aria-checked={chosen}
                      disabled={!!result}
                      onClick={() => setAnswers((a) => a.map((v, k) => (k === qi ? oi : v)))}
                      className={cn(
                        "flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors",
                        chosen && !r ? "border-primary bg-primary-soft" : "border-border hover:border-[var(--line-strong)]",
                        correct && "border-success bg-success/10",
                        wrongPick && "border-danger bg-danger/10",
                      )}
                    >
                      {correct ? <CheckCircle2 className="size-4 shrink-0 text-success" /> : wrongPick ? <XCircle className="size-4 shrink-0 text-danger" /> : (
                        <span className={cn("size-3.5 shrink-0 rounded-full border", chosen ? "border-primary bg-primary" : "border-[var(--line-strong)]")} />
                      )}
                      {opt}
                    </button>
                  );
                })}
              </div>
              {r?.explanation && <p className="mt-3 text-xs text-muted-foreground">From your notes: {r.explanation}</p>}
            </li>
          );
        })}
      </ol>
      {!result && (
        <div className="flex items-center gap-3">
          <Button onClick={() => submit.mutate()} loading={submit.isPending} disabled={answered === 0}>Submit answers</Button>
          <span className="text-xs text-muted-foreground">{answered} of {data.questions.length} answered{answered < data.questions.length ? " · unanswered count as wrong" : ""}</span>
        </div>
      )}
    </div>
  );
}

function ShortAnswers({ data }: { data: ShortAnswerResource }) {
  const [open, setOpen] = useState<Set<number>>(new Set());
  if (!data.questions.length) return <EmptyState icon={<ClipboardList />} title="No questions yet" />;
  return (
    <ol className="max-w-[75ch] space-y-3">
      {data.questions.map((q, i) => {
        const shown = open.has(i);
        return (
          <li key={i} className="surface rounded-xl px-5 py-4">
            <p className="text-sm font-medium">{i + 1}. {q.question}</p>
            <p className="mt-1 text-xs text-muted-foreground">Try answering in your head (or on paper) first.</p>
            <Button
              variant="link"
              size="sm"
              className="mt-2"
              aria-expanded={shown}
              onClick={() => setOpen((s) => {
                const n = new Set(s);
                if (n.has(i)) n.delete(i);
                else n.add(i);
                return n;
              })}
            >
              {shown ? "Hide model answer" : "Show model answer"}
            </Button>
            {shown && <Markdown className="mt-2" text={q.answer} />}
          </li>
        );
      })}
    </ol>
  );
}

function Concepts({ data }: { data: ConceptsResource }) {
  const list = useMemo(() => data.concepts, [data]);
  if (!list.length) return <EmptyState icon={<ClipboardList />} title="No concepts found" />;
  return (
    <dl className="grid gap-3 sm:grid-cols-2">
      {list.map((c, i) => (
        <div key={i} className="surface rounded-xl px-4 py-3">
          <dt className="text-sm font-semibold">{c.term}</dt>
          <dd className="mt-1 text-sm text-muted-foreground">{c.explanation}</dd>
        </div>
      ))}
    </dl>
  );
}

function Summary({ data }: { data: SummaryResource }) {
  return (
    <div className="surface max-w-[75ch] space-y-3 rounded-xl px-5 py-4">
      <Markdown text={data.summary} />
      {data.key_points.length > 0 && (
        <>
          <h3 className="text-sm font-semibold">Key points</h3>
          <Markdown text={data.key_points.map((k) => `- ${k}`).join("\n")} />
        </>
      )}
    </div>
  );
}
