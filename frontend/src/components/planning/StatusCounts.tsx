import { STATUS_META } from "@/components/study/Status";
import { TOPIC_STATUSES, type TopicStatus } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Legend-style counts per topic status (colour dot + label + number, so nothing relies on colour alone). */
export function StatusCounts({ counts, className }: { counts: Record<TopicStatus, number>; className?: string }) {
  return (
    <ul className={cn("flex flex-wrap gap-x-4 gap-y-1", className)}>
      {TOPIC_STATUSES.map((s) => (
        <li key={s} className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <span className={cn("size-2 rounded-full", STATUS_META[s].dot)} />
          {STATUS_META[s].label} <span className="tabular-nums text-foreground">{counts[s] ?? 0}</span>
        </li>
      ))}
    </ul>
  );
}

/** One horizontal bar split by status. */
export function StatusStack({ counts, className }: { counts: Record<TopicStatus, number>; className?: string }) {
  const total = TOPIC_STATUSES.reduce((n, s) => n + (counts[s] ?? 0), 0);
  if (!total) return <div className={cn("h-2 rounded-full bg-muted", className)} />;
  return (
    <div className={cn("flex h-2 overflow-hidden rounded-full bg-muted", className)} role="img"
      aria-label={TOPIC_STATUSES.map((s) => `${STATUS_META[s].label} ${counts[s] ?? 0}`).join(", ")}>
      {(["understood", "needs_revision", "learning", "confused"] as TopicStatus[]).map((s) =>
        counts[s] ? <div key={s} className={STATUS_META[s].dot} style={{ width: `${(100 * counts[s]) / total}%` }} /> : null,
      )}
    </div>
  );
}
