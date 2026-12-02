import { Coffee, FlaskConical, Pencil } from "lucide-react";

import { DAYS, DAYS_SHORT, type TimetableEntry } from "@/lib/api";
import { cn } from "@/lib/utils";

function toMin(t: string) {
  const [h, m] = t.split(":").map(Number);
  return h * 60 + m;
}

const NEUTRAL = "var(--line-strong)";

/**
 * Weekly timetable. Desktop: one column per day with entries stacked in time order.
 * Mobile: a per-day list. Entries are coloured by their subject; breaks are muted.
 * Pass `onEdit` to make entries clickable.
 */
export function WeekGrid({
  entries,
  onEdit,
  todayIndex,
}: {
  entries: TimetableEntry[];
  onEdit?: (entry: TimetableEntry) => void;
  todayIndex?: number;
}) {
  const usesSunday = entries.some((e) => e.day === 6);
  const days = Array.from({ length: usesSunday ? 7 : 6 }, (_, i) => i);
  const byDay = days.map((d) => entries.filter((e) => e.day === d).sort((a, b) => toMin(a.start_time) - toMin(b.start_time)));

  const card = (e: TimetableEntry) => {
    const color = e.kind === "break" ? NEUTRAL : e.subject_color || "var(--primary-base)";
    const title = e.subject_name || e.label || (e.kind === "break" ? "Break" : "Class");
    const Inner = onEdit ? "button" : "div";
    return (
      <Inner
        key={e.id}
        {...(onEdit ? { type: "button" as const, onClick: () => onEdit(e), "aria-label": `Edit ${title}, ${DAYS[e.day]} ${e.start_time}` } : {})}
        className={cn(
          "group w-full rounded-md border border-border bg-surface px-2 py-1.5 text-left text-xs transition-colors",
          e.kind === "break" && "bg-surface-2 text-muted-foreground",
          onEdit && "hover:border-[var(--line-strong)]",
        )}
        style={{ borderLeft: `3px solid ${color}` }}
      >
        <div className="flex items-center justify-between gap-1 text-[11px] tabular-nums text-muted-foreground">
          <span>
            {e.start_time}–{e.end_time}
          </span>
          {onEdit && <Pencil className="size-3 opacity-0 transition-opacity group-hover:opacity-100" />}
        </div>
        <div className="mt-0.5 flex items-center gap-1 font-medium leading-tight text-foreground">
          {e.kind === "lab" && <FlaskConical className="size-3 shrink-0 text-muted-foreground" />}
          {e.kind === "break" && <Coffee className="size-3 shrink-0" />}
          <span className={cn("line-clamp-2", e.kind === "break" && "text-muted-foreground")}>{title}</span>
        </div>
        {e.room && <div className="mt-0.5 text-[11px] text-muted-foreground">Room {e.room}</div>}
      </Inner>
    );
  };

  return (
    <>
      {/* desktop / tablet grid */}
      <div className="hidden overflow-x-auto md:block">
        <div className="grid min-w-[720px] gap-2" style={{ gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))` }}>
          {days.map((d, i) => (
            <div key={d} className="space-y-1.5">
              <div
                className={cn(
                  "rounded-md px-2 py-1 text-xs font-semibold",
                  todayIndex === d ? "bg-primary-soft text-violet-ink" : "text-muted-foreground",
                )}
              >
                {DAYS_SHORT[d]}
                {todayIndex === d && <span className="ml-1 font-normal">· today</span>}
              </div>
              {byDay[i].length ? byDay[i].map(card) : <p className="px-2 text-xs text-muted-foreground">No classes</p>}
            </div>
          ))}
        </div>
      </div>
      {/* phone list */}
      <div className="space-y-4 md:hidden">
        {days.map((d, i) =>
          byDay[i].length ? (
            <section key={d}>
              <h3 className={cn("mb-1.5 text-xs font-semibold", todayIndex === d ? "text-violet-ink" : "text-muted-foreground")}>
                {DAYS[d]}
                {todayIndex === d && " · today"}
              </h3>
              <div className="space-y-1.5">{byDay[i].map(card)}</div>
            </section>
          ) : null,
        )}
      </div>
    </>
  );
}

/** Monday = 0 index for the browser's current day. */
export function todayDayIndex() {
  return (new Date().getDay() + 6) % 7;
}
