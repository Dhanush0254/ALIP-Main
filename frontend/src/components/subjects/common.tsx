import { ArrowDown, ArrowUp, Check, X } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { STATUS_META } from "@/components/study/Status";
import { Button, IconButton } from "@/components/ui/Button";
import { FormField, Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Overlay";
import { Select } from "@/components/ui/Select";
import { TOPIC_STATUSES, type Rollup, type SubjectCard, type SubjectKind } from "@/lib/api";
import { daysLabel } from "@/lib/hooks";
import { cn } from "@/lib/utils";

/** Stacked bar of topic statuses plus a "% covered" figure. */
export function ProgressSummary({ progress, showLegend = true, className }: { progress: Rollup; showLegend?: boolean; className?: string }) {
  const total = progress.total;
  return (
    <div className={cn("space-y-1.5", className)}>
      <div className="flex items-baseline justify-between gap-2 text-xs">
        <span className="text-muted-foreground">
          {total ? `${progress.covered} of ${total} topics covered` : "No topics yet"}
        </span>
        <span className="font-semibold tabular-nums">{progress.completion_pct}%</span>
      </div>
      <div
        className="flex h-1.5 w-full overflow-hidden rounded-full bg-muted"
        role="img"
        aria-label={TOPIC_STATUSES.map((s) => `${STATUS_META[s].label}: ${progress.counts[s]}`).join(", ")}
      >
        {total > 0 &&
          (["understood", "needs_revision", "learning", "confused"] as const).map((s) =>
            progress.counts[s] ? (
              <span key={s} className={cn("h-full", STATUS_META[s].dot)} style={{ width: `${(100 * progress.counts[s]) / total}%` }} />
            ) : null,
          )}
      </div>
      {showLegend && total > 0 && (
        <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground">
          {TOPIC_STATUSES.filter((s) => progress.counts[s] > 0).map((s) => (
            <span key={s} className="inline-flex items-center gap-1">
              <span className={cn("size-1.5 rounded-full", STATUS_META[s].dot)} />
              {progress.counts[s]} {STATUS_META[s].label.toLowerCase()}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}

export function MoveButtons({
  label,
  onUp,
  onDown,
  first,
  last,
  disabled,
}: {
  label: string;
  onUp: () => void;
  onDown: () => void;
  first: boolean;
  last: boolean;
  disabled?: boolean;
}) {
  return (
    <span className="inline-flex">
      <IconButton label={`Move ${label} up`} size="icon-sm" disabled={first || disabled} onClick={onUp}>
        <ArrowUp />
      </IconButton>
      <IconButton label={`Move ${label} down`} size="icon-sm" disabled={last || disabled} onClick={onDown}>
        <ArrowDown />
      </IconButton>
    </span>
  );
}

export function swap<T>(list: T[], i: number, j: number) {
  const copy = list.slice();
  [copy[i], copy[j]] = [copy[j], copy[i]];
  return copy;
}

/** Inline text editor: shows children until editing, then an input with save / cancel. */
export function InlineEdit({
  value,
  editing,
  onCancel,
  onSave,
  label,
  saving,
  maxLength = 200,
}: {
  value: string;
  editing: boolean;
  onCancel: () => void;
  onSave: (v: string) => void;
  label: string;
  saving?: boolean;
  maxLength?: number;
}) {
  const [text, setText] = useState(value);
  useEffect(() => {
    if (editing) setText(value);
  }, [editing, value]);
  if (!editing) return null;
  const submit = (e?: FormEvent) => {
    e?.preventDefault();
    const t = text.trim();
    if (!t) return;
    if (t === value) onCancel();
    else onSave(t);
  };
  return (
    <form onSubmit={submit} className="flex min-w-0 flex-1 items-center gap-1">
      <Input
        aria-label={label}
        value={text}
        maxLength={maxLength}
        autoFocus
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && onCancel()}
        wrapperClassName="flex-1 min-w-0"
        className="h-8"
      />
      <IconButton label="Save" size="icon-sm" type="submit" disabled={!text.trim() || saving}>
        <Check />
      </IconButton>
      <IconButton label="Cancel" size="icon-sm" type="button" onClick={onCancel}>
        <X />
      </IconButton>
    </form>
  );
}

/** One-line "add something" form. */
export function AddInline({
  placeholder,
  onAdd,
  pending,
  label,
  className,
  autoFocus,
  onCancel,
}: {
  placeholder: string;
  onAdd: (title: string) => Promise<unknown> | void;
  pending?: boolean;
  label: string;
  className?: string;
  autoFocus?: boolean;
  onCancel?: () => void;
}) {
  const [text, setText] = useState("");
  return (
    <form
      className={cn("flex items-center gap-2", className)}
      onSubmit={async (e) => {
        e.preventDefault();
        const t = text.trim();
        if (!t) return;
        await onAdd(t);
        setText("");
      }}
    >
      <Input
        aria-label={placeholder}
        placeholder={placeholder}
        value={text}
        maxLength={200}
        autoFocus={autoFocus}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => e.key === "Escape" && onCancel?.()}
        wrapperClassName="flex-1 min-w-0"
        className="h-8"
      />
      <Button type="submit" size="sm" variant="secondary" disabled={!text.trim()} loading={pending}>
        {label}
      </Button>
      {onCancel && (
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      )}
    </form>
  );
}

export function ExamChip({ exam }: { exam: { title: string; days_left: number; exam_date: string } | null }) {
  if (!exam) return null;
  const urgent = exam.days_left <= 7;
  return (
    <span className={cn("text-xs", urgent ? "font-medium text-danger" : "text-muted-foreground")} title={exam.exam_date}>
      {exam.title} {daysLabel(exam.days_left)}
    </span>
  );
}

export interface SubjectFormValues {
  name: string;
  code: string;
  credits: string;
  faculty: string;
  kind: SubjectKind;
  exam_date: string;
}

export function subjectFormFrom(s?: Partial<SubjectCard>): SubjectFormValues {
  return {
    name: s?.name ?? "",
    code: s?.code ?? "",
    credits: s?.credits != null ? String(s.credits) : "",
    faculty: s?.faculty ?? "",
    kind: s?.kind ?? "theory",
    exam_date: "",
  };
}

/** Create / edit subject dialog. `withExam` shows the optional exam date (create only). */
export function SubjectFormModal({
  open,
  onOpenChange,
  title,
  initial,
  withExam,
  submitLabel,
  pending,
  onSubmit,
  extra,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  initial: SubjectFormValues;
  withExam?: boolean;
  submitLabel: string;
  pending?: boolean;
  onSubmit: (v: SubjectFormValues) => void;
  extra?: ReactNode;
}) {
  const [v, setV] = useState(initial);
  useEffect(() => {
    if (open) setV(initial);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);
  const creditsBad = v.credits !== "" && (isNaN(Number(v.credits)) || Number(v.credits) < 0 || Number(v.credits) > 20);
  const set = (k: keyof SubjectFormValues) => (e: { target: { value: string } }) => setV((o) => ({ ...o, [k]: e.target.value }));
  return (
    <Modal
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      footer={
        <>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button form="subject-form" type="submit" loading={pending} disabled={!v.name.trim() || creditsBad}>
            {submitLabel}
          </Button>
        </>
      }
    >
      <form
        id="subject-form"
        className="grid gap-4 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (v.name.trim() && !creditsBad) onSubmit(v);
        }}
      >
        <FormField label="Subject name" className="sm:col-span-2">
          {(p) => <Input {...p} value={v.name} onChange={set("name")} maxLength={120} autoFocus required placeholder="e.g. Database Management Systems" />}
        </FormField>
        <FormField label="Subject code">{(p) => <Input {...p} value={v.code} onChange={set("code")} maxLength={20} placeholder="CS3101" />}</FormField>
        <FormField label="Credits" error={creditsBad ? "Between 0 and 20" : undefined}>
          {(p) => <Input {...p} value={v.credits} onChange={set("credits")} inputMode="decimal" placeholder="3" />}
        </FormField>
        <FormField label="Faculty (optional)">{(p) => <Input {...p} value={v.faculty} onChange={set("faculty")} maxLength={80} />}</FormField>
        <FormField label="Type">
          {(p) => (
            <Select
              id={p.id}
              value={v.kind}
              onValueChange={(k) => setV((o) => ({ ...o, kind: k as SubjectKind }))}
              options={[
                { value: "theory", label: "Theory" },
                { value: "lab", label: "Lab" },
                { value: "other", label: "Other" },
              ]}
            />
          )}
        </FormField>
        {withExam && (
          <FormField label="Exam date (optional)" hint="Used to prioritise this subject as the exam approaches." className="sm:col-span-2">
            {(p) => <Input {...p} type="date" value={v.exam_date} onChange={set("exam_date")} />}
          </FormField>
        )}
        {extra}
      </form>
    </Modal>
  );
}

export function formValuesToBody(v: SubjectFormValues) {
  return {
    name: v.name.trim(),
    code: v.code.trim(),
    credits: v.credits === "" ? null : Number(v.credits),
    faculty: v.faculty.trim(),
    kind: v.kind,
  };
}

export const EXAM_KINDS = [
  { value: "mid", label: "Mid exam" },
  { value: "end", label: "End exam" },
  { value: "internal", label: "Internal" },
  { value: "lab", label: "Lab exam" },
  { value: "assignment", label: "Assignment" },
  { value: "other", label: "Other" },
];
