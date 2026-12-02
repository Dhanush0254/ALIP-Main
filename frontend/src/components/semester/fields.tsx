import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

/** Compact native select (works well inside editable tables and on phones). */
export const NativeSelect = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function NativeSelect(
  { className, children, ...props },
  ref,
) {
  return (
    <select
      ref={ref}
      className={cn("field h-9 w-full min-w-0 bg-surface px-2 text-sm text-foreground outline-none disabled:opacity-60", className)}
      {...props}
    >
      {children}
    </select>
  );
});

/** Compact native input for tables (time, short text). */
export const CellInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function CellInput(
  { className, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      className={cn(
        "field h-9 w-full min-w-0 bg-surface px-2 text-sm text-foreground outline-none placeholder:text-muted-foreground/70",
        className,
      )}
      {...props}
    />
  );
});

export const ENTRY_KINDS = [
  { value: "class", label: "Class" },
  { value: "lab", label: "Lab" },
  { value: "break", label: "Break" },
  { value: "other", label: "Other" },
] as const;

export const SUBJECT_KINDS = [
  { value: "theory", label: "Theory" },
  { value: "lab", label: "Lab" },
  { value: "other", label: "Other" },
] as const;

export const EXAM_KINDS = [
  { value: "mid", label: "Mid-term" },
  { value: "end", label: "End semester" },
  { value: "internal", label: "Internal" },
  { value: "lab", label: "Lab exam" },
  { value: "assignment", label: "Assignment" },
  { value: "other", label: "Other" },
] as const;

export function examKindLabel(kind: string) {
  return EXAM_KINDS.find((k) => k.value === kind)?.label ?? kind;
}

export function formatDay(date: string | null | undefined) {
  if (!date) return "—";
  const d = new Date(`${date}T00:00:00`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** Days from the student's today to an ISO date (negative = past). */
export function daysUntil(date: string) {
  const t = new Date();
  t.setHours(0, 0, 0, 0);
  const d = new Date(`${date}T00:00:00`);
  return Math.round((d.getTime() - t.getTime()) / 86_400_000);
}
