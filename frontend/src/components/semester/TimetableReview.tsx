import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, FileUp, Loader2, Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import { useId, useMemo, useRef, useState, type DragEvent, type ReactNode } from "react";

import { CellInput, ENTRY_KINDS, NativeSelect, SUBJECT_KINDS } from "@/components/semester/fields";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Toggles";
import { toast } from "@/components/ui/Toast";
import {
  api,
  DAYS,
  errorMessage,
  post,
  type DraftSubject,
  type EntryKind,
  type SubjectKind,
  type TimetableDraft,
  type TimetableEntry,
} from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const ACCEPT = ".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp";
const ALLOWED = ["pdf", "docx", "txt", "png", "jpg", "jpeg", "webp"];
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

const METHOD_LABEL: Record<TimetableDraft["method"], string> = {
  table: "Read from the document's table",
  text: "Read from the document's text",
  ocr: "Read from the image with OCR",
  llm: "Extracted with AI",
};

interface Row {
  k: number;
  day: number;
  start_time: string;
  end_time: string;
  label: string;
  subject_name: string;
  kind: EntryKind;
  room: string;
  period: number | null;
}
interface SubjRow extends DraftSubject {
  k: number;
}

export interface ImportResult {
  entries_saved: number;
  subjects_created: number;
  timetable: TimetableEntry[];
}

let seq = 1;
const nextKey = () => seq++;

function rowProblem(r: Row) {
  if (!TIME.test(r.start_time) || !TIME.test(r.end_time)) return "Use HH:MM times";
  if (r.end_time <= r.start_time) return "Ends before it starts";
  if (r.kind !== "break" && !r.subject_name.trim() && !r.label.trim()) return "Name the class";
  return null;
}

/**
 * Upload a timetable file, review what was extracted, correct it, then save it as structured entries.
 * Nothing is stored until "Save timetable" is pressed.
 */
export function TimetableReview({
  semesterId,
  onSaved,
  onDraft,
  hasExisting = false,
  saveLabel = "Save timetable",
  extraActions,
}: {
  semesterId: number;
  onSaved: (r: ImportResult) => void;
  /** Called with the parsed draft (e.g. so a wizard can prefill semester details). */
  onDraft?: (d: TimetableDraft) => void;
  hasExisting?: boolean;
  saveLabel?: string;
  extraActions?: ReactNode;
}) {
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const listId = useId();
  const [dragging, setDragging] = useState(false);
  const [fileName, setFileName] = useState<string | null>(null);
  const [draft, setDraft] = useState<TimetableDraft | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [subjects, setSubjects] = useState<SubjRow[]>([]);
  const [replace, setReplace] = useState(true);
  const [showErrors, setShowErrors] = useState(false);

  const parse = useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return (await api.post<TimetableDraft>("/timetable/parse", form)).data;
    },
    onSuccess: (d) => {
      setDraft(d);
      setRows(
        d.entries.map((e) => ({
          k: nextKey(),
          day: e.day,
          start_time: e.start_time,
          end_time: e.end_time,
          label: e.label ?? "",
          subject_name: e.kind === "break" ? "" : (e.subject_name ?? e.label ?? ""),
          kind: e.kind,
          room: e.room ?? "",
          period: e.period ?? null,
        })),
      );
      setSubjects(d.subjects.map((s) => ({ ...s, k: nextKey() })));
      setShowErrors(false);
      onDraft?.(d);
      if (!d.entries.length) toast.warning("No classes could be read automatically", { description: "Add them below, or try a clearer file." });
    },
    onError: (e) => toast.error("Couldn't read that timetable", { description: errorMessage(e) }),
  });

  const save = useMutation({
    mutationFn: () => {
      const names = new Map<string, SubjRow>();
      for (const s of subjects) if (s.name.trim()) names.set(s.name.trim().toLowerCase(), s);
      return post<ImportResult>(`/semesters/${semesterId}/timetable/import`, {
        subjects: [...names.values()].map((s) => ({ name: s.name.trim(), code: s.code.trim(), faculty: s.faculty.trim(), kind: s.kind })),
        entries: rows.map((r) => ({
          day: r.day,
          start_time: r.start_time,
          end_time: r.end_time,
          label: (r.label || r.subject_name).trim(),
          subject_name: r.kind === "break" ? "" : r.subject_name.trim(),
          kind: r.kind,
          room: r.room.trim(),
          period: r.period,
        })),
        replace,
      });
    },
    onSuccess: (r) => {
      toast.success("Timetable saved", {
        description: `${r.entries_saved} class slot${r.entries_saved === 1 ? "" : "s"} saved${r.subjects_created ? `, ${r.subjects_created} new subject${r.subjects_created === 1 ? "" : "s"} created` : ""}.`,
      });
      invalidateLearning(qc);
      void qc.invalidateQueries({ queryKey: ["subjects"] });
      onSaved(r);
    },
    onError: (e) => toast.error("Couldn't save the timetable", { description: errorMessage(e) }),
  });

  function pick(list: FileList | null) {
    const f = list?.[0];
    if (!f) return;
    const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
    if (ext === "doc") return void toast.error("Old .doc files aren't supported", { description: "Save it as .docx or PDF and try again." });
    if (!ALLOWED.includes(ext)) return void toast.error("Unsupported file type", { description: "Use PDF, Word (.docx), text, or a photo (PNG/JPG/WEBP)." });
    if (f.size > 20 * 1024 * 1024) return void toast.error("That file is larger than 20 MB");
    setFileName(f.name);
    parse.mutate(f);
  }

  const subjectNames = useMemo(() => subjects.map((s) => s.name.trim()).filter(Boolean), [subjects]);
  const problems = rows.map(rowProblem);
  const badRows = problems.filter(Boolean).length;
  const dupSubjects = subjectNames.length !== new Set(subjectNames.map((n) => n.toLowerCase())).size;
  const emptySubjects = subjects.some((s) => !s.name.trim());

  const update = (k: number, patch: Partial<Row>) => setRows((rs) => rs.map((r) => (r.k === k ? { ...r, ...patch } : r)));
  const updateSubj = (k: number, patch: Partial<SubjRow>) => setSubjects((ss) => ss.map((s) => (s.k === k ? { ...s, ...patch } : s)));

  function addRow() {
    const last = rows[rows.length - 1];
    setRows((rs) => [
      ...rs,
      { k: nextKey(), day: last?.day ?? 0, start_time: last?.end_time ?? "09:00", end_time: "", label: "", subject_name: "", kind: "class", room: "", period: null },
    ]);
  }

  function trySave() {
    setShowErrors(true);
    if (badRows || dupSubjects || emptySubjects) {
      toast.error("Fix the highlighted rows first", {
        description: dupSubjects ? "Two subjects have the same name." : emptySubjects ? "A subject has no name." : `${badRows} row(s) need attention.`,
      });
      return;
    }
    if (!rows.length && !subjects.length) return void toast.error("Nothing to save yet");
    save.mutate();
  }

  // ---------------------------------------------------------------- upload
  const uploader = (
    <div
      onDragOver={(e: DragEvent) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e: DragEvent) => {
        e.preventDefault();
        setDragging(false);
        pick(e.dataTransfer.files);
      }}
      className={cn(
        "flex flex-col items-center gap-3 rounded-xl border border-dashed border-[var(--line-strong)] bg-surface px-6 py-8 text-center transition-colors",
        dragging && "border-primary bg-primary-soft",
        draft && "py-4 sm:flex-row sm:justify-between sm:text-left",
      )}
    >
      <div className={cn("flex items-center gap-3", !draft && "flex-col")}>
        <span className="grid size-10 place-items-center rounded-lg bg-primary-soft text-violet-ink">
          {parse.isPending ? <Loader2 className="size-5 animate-spin" /> : <FileUp className="size-5" />}
        </span>
        <div>
          <p className="text-sm font-medium">
            {parse.isPending ? `Reading ${fileName ?? "file"}…` : draft ? `Extracted from ${fileName}` : "Upload your college timetable"}
          </p>
          <p className="text-xs text-muted-foreground">
            {draft ? "Upload a different file to start over." : "PDF, Word (.docx), text, or a clear photo/scan (PNG, JPG). Up to 20 MB."}
          </p>
        </div>
      </div>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        aria-label="Timetable file"
        onChange={(e) => {
          pick(e.target.files);
          e.target.value = "";
        }}
      />
      <Button variant={draft ? "secondary" : "primary"} size="sm" onClick={() => input.current?.click()} disabled={parse.isPending}>
        {draft ? <RotateCcw /> : <FileUp />} {draft ? "Choose another file" : "Choose file"}
      </Button>
    </div>
  );

  if (!draft) {
    return (
      <div className="space-y-3">
        {uploader}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-muted-foreground">
            You can also{" "}
            <button
              type="button"
              className="font-medium text-violet-ink hover:underline"
              onClick={() => {
                setDraft({ semester: null, subjects: [], entries: [], warnings: [], method: "text" });
                setFileName("manual entry");
                setRows([]);
                setSubjects([]);
              }}
            >
              enter it manually
            </button>
            .
          </p>
          {extraActions}
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------- review
  return (
    <div className="space-y-5">
      {fileName !== "manual entry" && uploader}

      {fileName !== "manual entry" && (
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <Badge tone="violet">{METHOD_LABEL[draft.method]}</Badge>
          <span>
            {rows.length} class slot{rows.length === 1 ? "" : "s"} · {subjects.length} subject{subjects.length === 1 ? "" : "s"} found. Check everything
            before saving — automatic extraction can make mistakes.
          </span>
        </div>
      )}
      {draft.warnings.length > 0 && (
        <ul className="space-y-1 rounded-lg border border-[color-mix(in_srgb,var(--amber)_35%,transparent)] bg-amber-soft px-3 py-2 text-sm text-foreground">
          {draft.warnings.map((w, i) => (
            <li key={i} className="flex gap-2">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber" />
              {w}
            </li>
          ))}
        </ul>
      )}

      <Card>
        <CardHeader title="Subjects" description="These become your subjects for the semester. Rename them to their full names if needed." />
        <CardBody className="space-y-2">
          {subjects.length === 0 && <p className="text-sm text-muted-foreground">No subjects yet. Add one, or they will be created from the class names below.</p>}
          {subjects.map((s) => {
            const dup = subjectNames.filter((n) => n.toLowerCase() === s.name.trim().toLowerCase()).length > 1;
            return (
              <div key={s.k} className="grid grid-cols-2 gap-2 rounded-lg border border-border p-2 sm:grid-cols-[2fr_1fr_1.5fr_1fr_auto] sm:border-0 sm:p-0">
                <CellInput
                  aria-label="Subject name"
                  placeholder="Subject name"
                  value={s.name}
                  maxLength={120}
                  className={cn("col-span-2 sm:col-span-1", showErrors && (!s.name.trim() || dup) && "border-danger")}
                  onChange={(e) => {
                    const old = s.name;
                    const v = e.target.value;
                    updateSubj(s.k, { name: v });
                    // keep class rows pointing at the renamed subject
                    if (old.trim()) setRows((rs) => rs.map((r) => (r.subject_name === old ? { ...r, subject_name: v } : r)));
                  }}
                />
                <CellInput aria-label="Subject code" placeholder="Code" value={s.code} maxLength={20} onChange={(e) => updateSubj(s.k, { code: e.target.value })} />
                <CellInput aria-label="Faculty" placeholder="Faculty (optional)" value={s.faculty} maxLength={80} onChange={(e) => updateSubj(s.k, { faculty: e.target.value })} />
                <NativeSelect aria-label="Subject type" value={s.kind} onChange={(e) => updateSubj(s.k, { kind: e.target.value as SubjectKind })}>
                  {SUBJECT_KINDS.map((k) => (
                    <option key={k.value} value={k.value}>{k.label}</option>
                  ))}
                </NativeSelect>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={`Remove ${s.name || "subject"}`}
                  className="justify-self-end"
                  onClick={() => setSubjects((ss) => ss.filter((x) => x.k !== s.k))}
                >
                  <Trash2 />
                </Button>
              </div>
            );
          })}
          <Button variant="ghost" size="sm" onClick={() => setSubjects((ss) => [...ss, { k: nextKey(), name: "", code: "", faculty: "", kind: "theory" }])}>
            <Plus /> Add subject
          </Button>
        </CardBody>
      </Card>

      <Card>
        <CardHeader title="Weekly classes" description="One row per class slot. Labs that span several periods should be a single row." />
        <CardBody>
          <datalist id={listId}>
            {subjectNames.map((n) => (
              <option key={n} value={n} />
            ))}
          </datalist>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-sm">
              <thead>
                <tr className="text-left text-xs text-muted-foreground">
                  <th className="pb-2 pr-2 font-medium">Day</th>
                  <th className="pb-2 pr-2 font-medium">Start</th>
                  <th className="pb-2 pr-2 font-medium">End</th>
                  <th className="pb-2 pr-2 font-medium">Subject</th>
                  <th className="pb-2 pr-2 font-medium">Type</th>
                  <th className="pb-2 pr-2 font-medium">Room</th>
                  <th className="pb-2 font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => {
                  const p = showErrors ? problems[i] : null;
                  return (
                    <tr key={r.k} className="align-top">
                      <td className="py-1 pr-2">
                        <NativeSelect aria-label="Day" value={r.day} className="w-32" onChange={(e) => update(r.k, { day: Number(e.target.value) })}>
                          {DAYS.map((d, di) => (
                            <option key={d} value={di}>{d}</option>
                          ))}
                        </NativeSelect>
                      </td>
                      <td className="py-1 pr-2">
                        <CellInput type="time" aria-label="Start time" value={r.start_time} className={cn("w-28", p && "border-danger")} onChange={(e) => update(r.k, { start_time: e.target.value })} />
                      </td>
                      <td className="py-1 pr-2">
                        <CellInput type="time" aria-label="End time" value={r.end_time} className={cn("w-28", p && "border-danger")} onChange={(e) => update(r.k, { end_time: e.target.value })} />
                      </td>
                      <td className="py-1 pr-2">
                        <CellInput
                          aria-label="Subject"
                          list={listId}
                          value={r.kind === "break" ? r.label : r.subject_name}
                          placeholder={r.kind === "break" ? "Break" : "Subject"}
                          maxLength={120}
                          className={cn("min-w-44", p && "border-danger")}
                          onChange={(e) => (r.kind === "break" ? update(r.k, { label: e.target.value }) : update(r.k, { subject_name: e.target.value, label: e.target.value }))}
                        />
                        {p && <p className="mt-0.5 text-[11px] text-danger">{p}</p>}
                      </td>
                      <td className="py-1 pr-2">
                        <NativeSelect aria-label="Type" value={r.kind} className="w-24" onChange={(e) => update(r.k, { kind: e.target.value as EntryKind })}>
                          {ENTRY_KINDS.map((k) => (
                            <option key={k.value} value={k.value}>{k.label}</option>
                          ))}
                        </NativeSelect>
                      </td>
                      <td className="py-1 pr-2">
                        <CellInput aria-label="Room" value={r.room} placeholder="—" maxLength={40} className="w-20" onChange={(e) => update(r.k, { room: e.target.value })} />
                      </td>
                      <td className="py-1">
                        <Button variant="ghost" size="icon-sm" aria-label="Remove row" onClick={() => setRows((rs) => rs.filter((x) => x.k !== r.k))}>
                          <Trash2 />
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {rows.length === 0 && <p className="py-2 text-sm text-muted-foreground">No class slots. Add them with the button below.</p>}
          <Button variant="ghost" size="sm" className="mt-2" onClick={addRow}>
            <Plus /> Add class slot
          </Button>
        </CardBody>
      </Card>

      <div className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
        {hasExisting ? (
          <label className="flex items-center gap-3 text-sm">
            <Switch checked={replace} onCheckedChange={setReplace} aria-label="Replace existing timetable" />
            <span>
              Replace my existing timetable
              <span className="block text-xs text-muted-foreground">{replace ? "Current class slots will be removed first." : "These slots will be added to the current ones."}</span>
            </span>
          </label>
        ) : (
          <p className="text-sm text-muted-foreground">Subjects are created automatically; you can edit everything later.</p>
        )}
        <div className="flex flex-wrap gap-2">
          {extraActions}
          <Button onClick={trySave} loading={save.isPending}>
            {!save.isPending && <Save />} {saveLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
