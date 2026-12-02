import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, ClipboardPaste, FileUp, Plus, ScrollText, Trash2, UploadCloud } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { type EdUnit, StructureEditor, editorProblems, fromEditable, toEditable } from "@/components/subjects/StructureEditor";
import { useBreadcrumb } from "@/components/ui/AppShell";
import { Button, IconButton } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ErrorState, InlineLoader, Skeleton } from "@/components/ui/Feedback";
import { FormField, Input } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/Layout";
import { Segmented } from "@/components/ui/Toggles";
import { toast } from "@/components/ui/Toast";
import { api, errorMessage, get, localToday, post, type SubjectDetail, type SyllabusDraft } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { cn } from "@/lib/utils";

const ACCEPT = ".pdf,.docx,.txt,.md,.png,.jpg,.jpeg,.webp";
const ALLOWED = ["pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"];

export default function SyllabusImport() {
  const { subjectId } = useParams();
  const id = Number(subjectId);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const fileInput = useRef<HTMLInputElement>(null);

  const [source, setSource] = useState<"file" | "paste">("file");
  const [pasted, setPasted] = useState("");
  const [dragging, setDragging] = useState(false);
  const [draft, setDraft] = useState<SyllabusDraft | null>(null);
  const [units, setUnits] = useState<EdUnit[]>([]);
  const [objectives, setObjectives] = useState<string[]>([]);
  const [code, setCode] = useState("");
  const [credits, setCredits] = useState("");
  const [mode, setMode] = useState<"replace" | "append">("replace");

  const subject = useQuery({
    queryKey: keys.subject(id),
    queryFn: () => get<SubjectDetail>(`/subjects/${id}`, { date: localToday() }),
    enabled: Number.isFinite(id),
  });
  useBreadcrumb(subject.data ? `${subject.data.name} · syllabus` : null);
  const hasUnits = (subject.data?.units.length ?? 0) > 0;

  function accept(d: SyllabusDraft) {
    setDraft(d);
    setUnits(toEditable(d.units));
    setObjectives(d.objectives ?? []);
    setCode(subject.data?.code ? "" : (d.subject?.code ?? ""));
    setCredits(subject.data?.credits != null || d.subject?.credits == null ? "" : String(d.subject.credits));
    setMode(hasUnits ? "append" : "replace");
  }

  const upload = useMutation({
    mutationFn: async (file: File) => {
      const f = new FormData();
      f.append("file", file);
      return (await api.post<SyllabusDraft>(`/subjects/${id}/syllabus`, f)).data;
    },
    onSuccess: accept,
    onError: (e) => toast.error("Couldn't read the syllabus", { description: errorMessage(e) }),
  });
  const parseText = useMutation({
    mutationFn: (text: string) => post<SyllabusDraft>(`/subjects/${id}/syllabus/text`, { text }),
    onSuccess: accept,
    onError: (e) => toast.error("Couldn't read the syllabus", { description: errorMessage(e) }),
  });

  const problems = editorProblems(units);
  const creditsBad = credits !== "" && (isNaN(Number(credits)) || Number(credits) < 0 || Number(credits) > 20);
  const apply = useMutation({
    mutationFn: () =>
      post<SubjectDetail>(`/subjects/${id}/structure/apply`, {
        units: fromEditable(units),
        mode,
        code: code.trim() || null,
        credits: credits === "" ? null : Number(credits),
        objectives: objectives.map((o) => o.trim()).filter(Boolean),
      }),
    onSuccess: (d) => {
      qc.setQueryData(keys.subject(id), d);
      invalidateLearning(qc);
      const topics = d.units.reduce((n, u) => n + u.topics.length, 0);
      toast.success("Syllabus saved", { description: `${d.units.length} units and ${topics} topics are ready to study.` });
      navigate(`/app/subjects/${id}`);
    },
    onError: (e) => toast.error("Couldn't save the structure", { description: errorMessage(e) }),
  });

  function pickFile(file: File | undefined) {
    if (!file) return;
    const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
    if (ext === "doc") return void toast.error("Old .doc files aren't supported - save it as .docx or PDF.");
    if (!ALLOWED.includes(ext)) return void toast.error("Unsupported file type", { description: "Use PDF, Word (.docx), text or an image." });
    if (file.size > 20 * 1024 * 1024) return void toast.error("The file is larger than 20 MB.");
    upload.mutate(file);
  }

  if (subject.isPending) return <Skeleton className="h-64" />;
  if (subject.isError) return <ErrorState error={subject.error} onRetry={() => subject.refetch()} />;
  const s = subject.data;
  const busy = upload.isPending || parseText.isPending;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow={
          <Link to={`/app/subjects/${id}`} className="inline-flex items-center gap-1 hover:underline">
            <ArrowLeft className="size-3" /> {s.name}
          </Link>
        }
        title={draft ? "Review the structure" : "Import syllabus"}
        description={
          draft
            ? "ALIP split the syllabus into units, topics and subtopics. Fix anything that's wrong, then save."
            : "Upload the official syllabus (or paste it). It is turned into units and topics that you can edit before anything is saved."
        }
      />

      {!draft && (
        <Card>
          <CardBody className="space-y-4">
            <Segmented
              label="Syllabus source"
              value={source}
              onChange={setSource}
              options={[
                { value: "file", label: "Upload file", icon: <FileUp className="size-4" /> },
                { value: "paste", label: "Paste text", icon: <ClipboardPaste className="size-4" /> },
              ]}
            />
            {source === "file" ? (
              <div
                onDragOver={(e: DragEvent) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e: DragEvent) => {
                  e.preventDefault();
                  setDragging(false);
                  pickFile(e.dataTransfer.files?.[0]);
                }}
                className={cn(
                  "flex flex-col items-center gap-3 rounded-xl border border-dashed border-[var(--line-strong)] px-6 py-10 text-center",
                  dragging && "border-primary bg-primary-soft",
                )}
              >
                <span className="grid size-10 place-items-center rounded-lg bg-primary-soft text-violet-ink">
                  <UploadCloud className="size-5" />
                </span>
                <div>
                  <p className="text-sm font-medium">Drop the syllabus here</p>
                  <p className="text-xs text-muted-foreground">PDF, Word (.docx), text, or a photo/scan · up to 20 MB. A file with several courses is fine - the section for this subject is used.</p>
                </div>
                <input
                  ref={fileInput}
                  type="file"
                  accept={ACCEPT}
                  className="sr-only"
                  onChange={(e) => {
                    pickFile(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                {busy ? (
                  <InlineLoader label="Reading the syllabus…" />
                ) : (
                  <Button onClick={() => fileInput.current?.click()}>Choose file</Button>
                )}
              </div>
            ) : (
              <form
                className="space-y-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (pasted.trim().length >= 20) parseText.mutate(pasted);
                }}
              >
                <FormField label="Syllabus text" hint="Paste the units as they appear, e.g. “UNIT I Introduction: topic, topic …”.">
                  {(p) => (
                    <textarea
                      {...p}
                      value={pasted}
                      onChange={(e) => setPasted(e.target.value)}
                      rows={12}
                      maxLength={200000}
                      className="field w-full px-3 py-2 font-mono text-xs outline-none"
                    />
                  )}
                </FormField>
                <div className="flex justify-end">
                  <Button type="submit" disabled={pasted.trim().length < 20} loading={parseText.isPending}>
                    <ScrollText /> Extract structure
                  </Button>
                </div>
              </form>
            )}
          </CardBody>
        </Card>
      )}

      {draft && (
        <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
          <div className="order-2 min-w-0 lg:order-1">
            <StructureEditor units={units} onChange={setUnits} />
          </div>
          <aside className="order-1 space-y-4 lg:order-2">
            <Card>
              <CardBody className="space-y-3">
                <p className="text-xs text-muted-foreground">
                  Extracted with the {draft.method === "llm" ? "AI parser" : "built-in parser"}.
                </p>
                {draft.warnings.length > 0 && (
                  <ul className="space-y-1.5">
                    {draft.warnings.map((w, i) => (
                      <li key={i} className="flex gap-2 rounded-lg bg-amber-soft px-2.5 py-2 text-xs text-amber">
                        <AlertTriangle className="mt-0.5 size-3.5 shrink-0" /> {w}
                      </li>
                    ))}
                  </ul>
                )}
                {hasUnits && (
                  <div className="space-y-1.5">
                    <p className="text-xs font-medium">This subject already has {s.units.length} units.</p>
                    <Segmented
                      label="Save mode"
                      size="sm"
                      value={mode}
                      onChange={setMode}
                      options={[
                        { value: "append", label: "Add to them" },
                        { value: "replace", label: "Replace them" },
                      ]}
                    />
                    {mode === "replace" && (
                      <p className="text-xs text-danger">Replacing deletes the existing units and topics, including their progress.</p>
                    )}
                  </div>
                )}
                {problems.length > 0 && (
                  <ul className="space-y-0.5 text-xs text-danger" role="alert">
                    {problems.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                )}
                <Button className="w-full" disabled={problems.length > 0 || creditsBad} loading={apply.isPending} onClick={() => apply.mutate()}>
                  Save structure
                </Button>
                <Button
                  variant="ghost"
                  className="w-full"
                  onClick={() => {
                    setDraft(null);
                    setUnits([]);
                  }}
                >
                  Start over
                </Button>
              </CardBody>
            </Card>

            {(!s.code || s.credits == null) && (
              <Card>
                <CardHeader title="Detected details" description="Filled in only where the subject has none yet." />
                <CardBody className="grid grid-cols-2 gap-3">
                  {!s.code && <FormField label="Code">{(p) => <Input {...p} value={code} maxLength={20} onChange={(e) => setCode(e.target.value)} />}</FormField>}
                  {s.credits == null && (
                    <FormField label="Credits" error={creditsBad ? "0-20" : undefined}>
                      {(p) => <Input {...p} value={credits} inputMode="decimal" onChange={(e) => setCredits(e.target.value)} />}
                    </FormField>
                  )}
                </CardBody>
              </Card>
            )}

            <Card>
              <CardHeader title="Course objectives" />
              <CardBody className="space-y-2">
                {objectives.length === 0 && <p className="text-xs text-muted-foreground">None detected.</p>}
                {objectives.map((o, i) => (
                  <div key={i} className="flex items-start gap-1">
                    <textarea
                      aria-label={`Objective ${i + 1}`}
                      value={o}
                      rows={2}
                      maxLength={300}
                      onChange={(e) => setObjectives(objectives.map((x, j) => (j === i ? e.target.value : x)))}
                      className="field flex-1 resize-none px-2 py-1 text-xs outline-none"
                    />
                    <IconButton label={`Remove objective ${i + 1}`} size="icon-sm" onClick={() => setObjectives(objectives.filter((_, j) => j !== i))}>
                      <Trash2 />
                    </IconButton>
                  </div>
                ))}
                <Button variant="ghost" size="sm" onClick={() => setObjectives([...objectives, ""])}>
                  <Plus /> Add objective
                </Button>
              </CardBody>
            </Card>
          </aside>
        </div>
      )}
    </div>
  );
}
