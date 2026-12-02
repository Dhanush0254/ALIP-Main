import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  File as FileIcon,
  FileImage,
  FileText,
  Loader2,
  MoreHorizontal,
  Pencil,
  RefreshCw,
  Replace,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { useEffect, useRef, useState, type DragEvent } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { ConfirmModal, Modal } from "@/components/ui/Overlay";
import { Menu } from "@/components/ui/Popups";
import { toast } from "@/components/ui/Toast";
import { api, del, errorMessage, get, openMaterialFile, patch, type Material } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { cn, formatBytes, timeAgo } from "@/lib/utils";

export const MATERIAL_ACCEPT = ".pdf,.docx,.txt,.md,.png,.jpg,.jpeg,.webp";
const ALLOWED = ["pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"];
const MAX_MB = 20;

export interface MaterialScope {
  subjectId?: number;
  unitId?: number;
  topicId?: number;
}

function scopeParams(s: MaterialScope, includeChildren = true) {
  return { subject_id: s.subjectId, unit_id: s.unitId, topic_id: s.topicId, include_children: includeChildren };
}

export function useMaterials(scope: MaterialScope, includeChildren = true) {
  const p = scopeParams(scope, includeChildren);
  return useQuery({
    queryKey: ["materials", p],
    queryFn: () => get<Material[]>("/materials", p),
    // poll while anything is still being processed
    refetchInterval: (q) => ((q.state.data ?? []).some((m) => m.status === "queued" || m.status === "processing") ? 1500 : false),
  });
}

function checkFile(f: File) {
  const ext = f.name.split(".").pop()?.toLowerCase() ?? "";
  if (ext === "doc") return `${f.name}: old .doc files aren't supported - save as .docx or PDF.`;
  if (!ALLOWED.includes(ext)) return `${f.name}: unsupported type.`;
  if (f.size > MAX_MB * 1024 * 1024) return `${f.name} is larger than ${MAX_MB} MB.`;
  if (f.size === 0) return `${f.name} is empty.`;
  return null;
}

/** Drop zone that uploads one or more files straight into a subject, unit or topic. */
export function MaterialUploader({ scope, label, compact = false }: { scope: MaterialScope; label: string; compact?: boolean }) {
  const qc = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);

  const upload = useMutation({
    mutationFn: async (files: File[]) => {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      if (scope.topicId) form.append("topic_id", String(scope.topicId));
      else if (scope.unitId) form.append("unit_id", String(scope.unitId));
      else if (scope.subjectId) form.append("subject_id", String(scope.subjectId));
      return (
        await api.post<Material[]>("/materials", form, {
          onUploadProgress: (e) => e.total && setProgress(Math.round((100 * e.loaded) / e.total)),
        })
      ).data;
    },
    onSuccess: (docs) => {
      toast.success(`${docs.length} file${docs.length > 1 ? "s" : ""} uploaded`, { description: "Processing has started. You can keep working." });
      void qc.invalidateQueries({ queryKey: ["materials"] });
      invalidateLearning(qc);
    },
    onError: (e) => toast.error("Upload failed", { description: errorMessage(e) }),
    onSettled: () => setProgress(null),
  });

  function handle(list: FileList | null) {
    if (!list?.length) return;
    const files = Array.from(list).slice(0, 10);
    const problems = files.map(checkFile).filter(Boolean) as string[];
    if (problems.length) {
      toast.error("Some files can't be uploaded", { description: problems.join(" ") });
      return;
    }
    upload.mutate(files);
  }

  return (
    <div
      onDragOver={(e: DragEvent) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e: DragEvent) => {
        e.preventDefault();
        setDragging(false);
        handle(e.dataTransfer.files);
      }}
      className={cn(
        "flex flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--line-strong)] bg-surface text-center transition-colors",
        compact ? "px-4 py-4 sm:flex-row sm:justify-between sm:text-left" : "px-6 py-8",
        dragging && "border-primary bg-primary-soft",
      )}
    >
      <div className={cn("flex items-center gap-3", !compact && "flex-col")}>
        <span className="grid size-9 place-items-center rounded-lg bg-primary-soft text-violet-ink">
          {upload.isPending ? <Loader2 className="size-4 animate-spin" /> : <UploadCloud className="size-4" />}
        </span>
        <div>
          <p className="text-sm font-medium">{upload.isPending ? `Uploading… ${progress ?? 0}%` : `Add notes to ${label}`}</p>
          <p className="text-xs text-muted-foreground">PDF, Word, text, or photos/scans of notes · up to {MAX_MB} MB each · several at once</p>
        </div>
      </div>
      <input ref={input} type="file" multiple accept={MATERIAL_ACCEPT} className="sr-only" onChange={(e) => {
        handle(e.target.files);
        e.target.value = "";
      }} />
      <Button variant="secondary" size="sm" onClick={() => input.current?.click()} disabled={upload.isPending}>
        Choose files
      </Button>
    </div>
  );
}

function StatusPill({ m }: { m: Material }) {
  if (m.status === "ready")
    return (
      <span className="inline-flex items-center gap-1 text-xs text-success">
        <CheckCircle2 className="size-3.5" /> Ready{m.ocr_used ? " · OCR" : ""}
      </span>
    );
  if (m.status === "queued" || m.status === "processing")
    return (
      <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
        <Loader2 className="size-3.5 animate-spin" /> {m.status === "queued" ? "Queued" : "Processing"}
      </span>
    );
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs", m.status === "needs_ocr" ? "text-amber" : "text-danger")}>
      <AlertTriangle className="size-3.5" /> {m.status === "needs_ocr" ? "Couldn't read text" : "Failed"}
    </span>
  );
}

function fileIcon(ext: string) {
  if (["png", "jpg", "jpeg", "webp"].includes(ext)) return <FileImage className="size-4" />;
  if (["pdf", "docx", "txt", "md"].includes(ext)) return <FileText className="size-4" />;
  return <FileIcon className="size-4" />;
}

/** List of materials for a scope with rename / replace / reprocess / delete. */
export function MaterialList({
  scope,
  includeChildren = true,
  showContext = true,
  emptyHint,
}: {
  scope: MaterialScope;
  includeChildren?: boolean;
  showContext?: boolean;
  emptyHint?: string;
}) {
  const qc = useQueryClient();
  const list = useMaterials(scope, includeChildren);
  const [renaming, setRenaming] = useState<Material | null>(null);
  const [name, setName] = useState("");
  const replaceInput = useRef<HTMLInputElement>(null);
  const [replacing, setReplacing] = useState<Material | null>(null);
  const [deleting, setDeleting] = useState<Material | null>(null);

  // when processing finishes, refresh topic/lesson state that depends on it
  const wasBusy = useRef(false);
  useEffect(() => {
    const busy = (list.data ?? []).some((m) => m.status === "queued" || m.status === "processing");
    if (wasBusy.current && !busy) invalidateLearning(qc);
    wasBusy.current = busy;
  }, [list.data, qc]);

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["materials"] });
    invalidateLearning(qc);
  };
  const rename = useMutation({
    mutationFn: (v: { id: number; name: string }) => patch(`/materials/${v.id}`, { display_name: v.name }),
    onSuccess: () => {
      setRenaming(null);
      refresh();
    },
    onError: (e) => toast.error("Couldn't rename", { description: errorMessage(e) }),
  });
  const reprocess = useMutation({
    mutationFn: (id: number) => api.post(`/materials/${id}/reprocess`),
    onSuccess: refresh,
    onError: (e) => toast.error("Couldn't reprocess", { description: errorMessage(e) }),
  });
  const replace = useMutation({
    mutationFn: async (v: { id: number; file: File }) => {
      const f = new FormData();
      f.append("file", v.file);
      return api.put(`/materials/${v.id}/file`, f);
    },
    onSuccess: () => {
      toast.success("File replaced", { description: "It is being processed again." });
      refresh();
    },
    onError: (e) => toast.error("Couldn't replace the file", { description: errorMessage(e) }),
  });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/materials/${id}`),
    onSuccess: () => {
      toast.success("Material removed");
      refresh();
    },
    onError: (e) => toast.error("Couldn't remove it", { description: errorMessage(e) }),
  });

  if (list.isPending)
    return (
      <div className="space-y-2">
        <Skeleton className="h-14" />
        <Skeleton className="h-14" />
      </div>
    );
  if (list.isError) return <ErrorState error={list.error} onRetry={() => list.refetch()} />;
  if (!list.data.length)
    return <EmptyState icon={<FileText />} title="No materials yet" description={emptyHint ?? "Upload your notes and they will appear here."} />;

  return (
    <>
      <ul className="divide-y divide-border overflow-hidden rounded-xl border border-border bg-surface">
        {list.data.map((m) => (
          <li key={m.id} className="flex items-start gap-3 px-4 py-3">
            <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-md bg-muted text-muted-foreground">{fileIcon(m.mime)}</span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <button
                  type="button"
                  onClick={() => void openMaterialFile(m.id, m.name).catch((e) => toast.error("Couldn't open file", { description: errorMessage(e) }))}
                  className="truncate text-left text-sm font-medium hover:underline"
                >
                  {m.name}
                </button>
                <Badge>{m.mime.toUpperCase()}</Badge>
                <StatusPill m={m} />
              </div>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {showContext && (m.topic_title ? `Topic: ${m.topic_title} · ` : m.unit_title ? `Unit: ${m.unit_title} · ` : "Whole subject · ")}
                {formatBytes(m.size_bytes)}
                {m.status === "ready" && ` · ${m.chunk_count} passages`} · {timeAgo(m.uploaded_at)}
              </p>
              {(m.status === "failed" || m.status === "needs_ocr") && <p className="mt-1 text-xs text-muted-foreground">{m.status_detail}</p>}
            </div>
            <Menu
              trigger={
                <button type="button" aria-label={`Actions for ${m.name}`} className="grid size-8 place-items-center rounded-md text-muted-foreground hover:bg-muted">
                  <MoreHorizontal className="size-4" />
                </button>
              }
              items={[
                { label: "Open", icon: <Download />, onSelect: () => void openMaterialFile(m.id, m.name).catch((e) => toast.error("Couldn't open file", { description: errorMessage(e) })) },
                { label: "Rename", icon: <Pencil />, onSelect: () => { setRenaming(m); setName(m.name); } },
                { label: "Replace file", icon: <Replace />, onSelect: () => { setReplacing(m); replaceInput.current?.click(); } },
                { label: "Reprocess", icon: <RefreshCw />, onSelect: () => reprocess.mutate(m.id) },
                "separator",
                { label: "Delete", icon: <Trash2 />, danger: true, onSelect: () => setDeleting(m) },
              ]}
            />
          </li>
        ))}
      </ul>
      <input
        ref={replaceInput}
        type="file"
        accept={MATERIAL_ACCEPT}
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f || !replacing) return;
          const problem = checkFile(f);
          if (problem) return void toast.error(problem);
          replace.mutate({ id: replacing.id, file: f });
        }}
      />
      <Modal
        open={!!renaming}
        onOpenChange={(o) => !o && setRenaming(null)}
        title="Rename material"
        footer={
          <>
            <Button variant="ghost" onClick={() => setRenaming(null)}>Cancel</Button>
            <Button loading={rename.isPending} disabled={!name.trim()} onClick={() => renaming && rename.mutate({ id: renaming.id, name: name.trim() })}>
              Save
            </Button>
          </>
        }
      >
        <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} aria-label="Material name" autoFocus />
      </Modal>
      <ConfirmModal
        open={!!deleting}
        onOpenChange={(o) => !o && setDeleting(null)}
        title="Delete this material?"
        description={`"${deleting?.name ?? ""}" and its indexed passages will be removed. Lessons built from it will be rebuilt from your other notes.`}
        confirmLabel="Delete"
        onConfirm={async () => {
          if (deleting) await remove.mutateAsync(deleting.id);
          setDeleting(null);
        }}
      />
    </>
  );
}
