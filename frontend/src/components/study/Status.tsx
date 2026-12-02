import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, ChevronDown, Circle, CircleDashed, HelpCircle, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";

import { Menu } from "@/components/ui/Popups";
import { toast } from "@/components/ui/Toast";
import { errorMessage, localToday, post, type Grounding, type Generator, type TopicProgress, type TopicStatus } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { cn } from "@/lib/utils";

export const STATUS_META: Record<TopicStatus, { label: string; className: string; dot: string; icon: ReactNode }> = {
  not_started: { label: "Not started", className: "bg-muted text-muted-foreground", dot: "bg-[var(--line-strong)]", icon: <CircleDashed /> },
  learning: { label: "Learning", className: "bg-primary-soft text-violet-ink", dot: "bg-primary", icon: <Circle /> },
  understood: { label: "Understood", className: "bg-success/12 text-success", dot: "bg-success", icon: <Check /> },
  confused: { label: "Confused", className: "bg-danger/10 text-danger", dot: "bg-danger", icon: <HelpCircle /> },
  needs_revision: { label: "Needs revision", className: "bg-amber-soft text-amber", dot: "bg-amber", icon: <RotateCcw /> },
};

export function StatusBadge({ status, className }: { status: TopicStatus; className?: string }) {
  const m = STATUS_META[status];
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium leading-4 [&_svg]:size-3",
        m.className,
        className,
      )}
    >
      {m.icon}
      {m.label}
    </span>
  );
}

export function StatusDot({ status, className }: { status: TopicStatus; className?: string }) {
  return <span aria-label={STATUS_META[status].label} className={cn("inline-block size-2 shrink-0 rounded-full", STATUS_META[status].dot, className)} />;
}

/** Badge that opens a menu to set the status manually (the student always has the final say). */
export function StatusMenu({
  topicId,
  status,
  onChanged,
  size = "sm",
}: {
  topicId: number;
  status: TopicStatus;
  onChanged?: (p: TopicProgress) => void;
  size?: "sm" | "md";
}) {
  const qc = useQueryClient();
  const mut = useMutation({
    mutationFn: (s: TopicStatus) => post<TopicProgress>(`/topics/${topicId}/status`, { status: s }, { date: localToday() }),
    onSuccess: (p) => {
      invalidateLearning(qc);
      onChanged?.(p);
      toast.success(`Marked as ${STATUS_META[p.status].label.toLowerCase()}`);
    },
    onError: (e) => toast.error("Couldn't update the status", { description: errorMessage(e) }),
  });
  return (
    <Menu
      trigger={
        <button
          type="button"
          disabled={mut.isPending}
          className={cn(
            "inline-flex items-center gap-1 rounded-md transition-opacity hover:opacity-80 disabled:opacity-50",
            size === "md" && "text-sm",
          )}
          aria-label={`Status: ${STATUS_META[status].label}. Change status`}
        >
          <StatusBadge status={status} className={size === "md" ? "px-2 py-1 text-xs" : undefined} />
          <ChevronDown className="size-3.5 text-muted-foreground" />
        </button>
      }
      items={(Object.keys(STATUS_META) as TopicStatus[]).map((s) => ({
        label: STATUS_META[s].label,
        icon: STATUS_META[s].icon,
        onSelect: () => s !== status && mut.mutate(s),
      }))}
    />
  );
}

/** Honest label for where generated text came from. */
export function GroundingNote({ grounding, generator, className }: { grounding: Grounding | ""; generator: Generator | ""; className?: string }) {
  if (!grounding) return null;
  const text: Record<Grounding, string> = {
    notes: generator === "llm" ? "Written by AI from your notes" : "Taken directly from your notes",
    partial: "From your notes, plus clearly marked general knowledge",
    supplementary: "General knowledge — not found in your notes",
    none: "Nothing in your notes covers this yet",
  };
  const tone: Record<Grounding, string> = {
    notes: "text-success",
    partial: "text-amber",
    supplementary: "text-amber",
    none: "text-muted-foreground",
  };
  return (
    <span className={cn("inline-flex items-center gap-1.5 text-xs", tone[grounding], className)}>
      <span className={cn("size-1.5 rounded-full bg-current")} />
      {text[grounding]}
    </span>
  );
}
