import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Inbox, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ConfirmModal } from "@/components/ui/Overlay";
import { Select } from "@/components/ui/Select";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, get, patch, type Material, type SubjectCard, type SubjectDetail } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { formatBytes, timeAgo } from "@/lib/utils";

/**
 * Files uploaded before the academic structure existed (earlier version of the app) have no subject.
 * This lets the student file each one under a subject, unit or topic - or delete it. Renders nothing when empty.
 */
export function UnassignedMaterials({ subjects }: { subjects: SubjectCard[] }) {
  const list = useQuery({ queryKey: ["materials", { unassigned: true }], queryFn: () => get<Material[]>("/materials", { unassigned: true }) });
  if (!list.data?.length) return null;
  return (
    <Card>
      <CardHeader
        icon={<Inbox />}
        title="Unsorted materials"
        description="These files were uploaded before your subjects were set up. File each one where it belongs so lessons and the tutor can use it."
      />
      <CardBody className="space-y-3">
        {list.data.map((m) => (
          <AssignRow key={m.id} material={m} subjects={subjects} />
        ))}
      </CardBody>
    </Card>
  );
}

function AssignRow({ material, subjects }: { material: Material; subjects: SubjectCard[] }) {
  const qc = useQueryClient();
  const [subjectId, setSubjectId] = useState<string>();
  const [target, setTarget] = useState<string>("subject");
  const detail = useQuery({
    queryKey: ["subject", Number(subjectId)],
    queryFn: () => get<SubjectDetail>(`/subjects/${subjectId}`),
    enabled: !!subjectId,
  });
  const options = [{ value: "subject", label: "Whole subject" }];
  for (const u of detail.data?.units ?? []) {
    options.push({ value: `unit:${u.id}`, label: `Unit: ${u.title}` });
    for (const t of u.topics) options.push({ value: `topic:${t.id}`, label: `   Topic: ${t.title}` });
  }
  const done = () => {
    void qc.invalidateQueries({ queryKey: ["materials"] });
    invalidateLearning(qc);
  };
  const assign = useMutation({
    mutationFn: () => {
      const [kind, id] = target.split(":");
      return patch(`/materials/${material.id}`, {
        move: true,
        subject_id: Number(subjectId),
        unit_id: kind === "unit" ? Number(id) : undefined,
        topic_id: kind === "topic" ? Number(id) : undefined,
      });
    },
    onSuccess: () => {
      toast.success(`"${material.name}" filed`);
      done();
    },
    onError: (e) => toast.error("Couldn't move the file", { description: errorMessage(e) }),
  });
  const remove = useMutation({ mutationFn: () => del(`/materials/${material.id}`), onSuccess: done });

  return (
    <div className="flex flex-col gap-2 rounded-lg border border-border p-3 lg:flex-row lg:items-center">
      <div className="flex min-w-0 flex-1 items-center gap-2">
        <FileText className="size-4 shrink-0 text-muted-foreground" />
        <div className="min-w-0">
          <p className="truncate text-sm font-medium">{material.name}</p>
          <p className="text-xs text-muted-foreground">
            {formatBytes(material.size_bytes)} · {timeAgo(material.uploaded_at)}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Select
          aria-label="Subject"
          className="w-48"
          value={subjectId}
          onValueChange={(v) => {
            setSubjectId(v);
            setTarget("subject");
          }}
          placeholder="Choose subject"
          options={subjects.map((s) => ({ value: String(s.id), label: s.name }))}
        />
        <Select aria-label="Unit or topic" className="w-56" value={target} onValueChange={setTarget} options={options} disabled={!subjectId} />
        <Button size="sm" disabled={!subjectId} loading={assign.isPending} onClick={() => assign.mutate()}>
          Move
        </Button>
        <ConfirmModal
          trigger={
            <Button size="icon-sm" variant="ghost" aria-label={`Delete ${material.name}`}>
              <Trash2 />
            </Button>
          }
          title="Delete this file?"
          description={`"${material.name}" will be removed permanently.`}
          confirmLabel="Delete"
          onConfirm={() => remove.mutateAsync()}
        />
      </div>
    </div>
  );
}
