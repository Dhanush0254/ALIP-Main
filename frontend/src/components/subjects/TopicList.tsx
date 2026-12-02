import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CornerDownRight, FileText, FolderInput, ListPlus, MoreHorizontal, Pencil, RotateCcw, Star, Trash2, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { AddInline, InlineEdit, MoveButtons, swap } from "@/components/subjects/common";
import { StatusMenu } from "@/components/study/Status";
import { IconButton } from "@/components/ui/Button";
import { ConfirmModal, Modal } from "@/components/ui/Overlay";
import { Menu } from "@/components/ui/Popups";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, patch, post, type TopicNode } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";

/** Shared mutation helper: run, refresh every learning view, toast on failure. */
function useStructureMutation<V>(fn: (v: V) => Promise<unknown>, failMsg: string, onDone?: () => void) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      invalidateLearning(qc);
      onDone?.();
    },
    onError: (e) => toast.error(failMsg, { description: errorMessage(e) }),
  });
}

/**
 * Editable list of a unit's topics: status, link to the learning page, rename, reorder, move to another unit,
 * subtopics (add / delete), delete. Used by the subject workspace and the unit workspace.
 */
export function TopicList({
  unitId,
  topics,
  units,
  emptyText = "No topics in this unit yet.",
}: {
  unitId: number;
  topics: TopicNode[];
  /** other units of the subject, for "move to unit" */
  units?: { id: number; title: string }[];
  emptyText?: string;
}) {
  const [adding, setAdding] = useState(false);
  const reorder = useStructureMutation(
    (ids: number[]) => post(`/units/${unitId}/topics/reorder`, { ids }),
    "Couldn't reorder topics",
  );
  const add = useStructureMutation(
    (title: string) => post(`/units/${unitId}/topics`, { title }),
    "Couldn't add the topic",
  );

  return (
    <div>
      {topics.length === 0 ? (
        <p className="px-4 py-3 text-sm text-muted-foreground">{emptyText}</p>
      ) : (
        <ul className="divide-y divide-border">
          {topics.map((t, i) => (
            <TopicRow
              key={t.id}
              topic={t}
              unitId={unitId}
              units={units}
              first={i === 0}
              last={i === topics.length - 1}
              reordering={reorder.isPending}
              onMove={(d) => reorder.mutate(swap(topics, i, i + d).map((x) => x.id))}
            />
          ))}
        </ul>
      )}
      <div className="border-t border-border px-4 py-2.5">
        {adding ? (
          <AddInline
            placeholder="New topic title"
            label="Add"
            autoFocus
            pending={add.isPending}
            onAdd={(title) => add.mutateAsync(title)}
            onCancel={() => setAdding(false)}
          />
        ) : (
          <Button variant="ghost" size="sm" onClick={() => setAdding(true)}>
            <ListPlus /> Add topic
          </Button>
        )}
      </div>
    </div>
  );
}

function TopicRow({
  topic,
  unitId,
  units,
  first,
  last,
  reordering,
  onMove,
}: {
  topic: TopicNode;
  unitId: number;
  units?: { id: number; title: string }[];
  first: boolean;
  last: boolean;
  reordering: boolean;
  onMove: (delta: number) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [addingSub, setAddingSub] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [moving, setMoving] = useState(false);
  const [target, setTarget] = useState<string>("");

  const rename = useStructureMutation(
    (title: string) => patch(`/topics/${topic.id}`, { title }),
    "Couldn't rename the topic",
    () => setEditing(false),
  );
  const important = useStructureMutation(
    () => patch(`/topics/${topic.id}`, { is_important: !topic.is_important }),
    "Couldn't update the topic",
  );
  const remove = useStructureMutation(() => del(`/topics/${topic.id}`), "Couldn't delete the topic", () =>
    toast.success("Topic deleted"),
  );
  const move = useStructureMutation(
    (unit_id: number) => patch(`/topics/${topic.id}`, { unit_id }),
    "Couldn't move the topic",
    () => {
      setMoving(false);
      toast.success("Topic moved");
    },
  );
  const addSub = useStructureMutation(
    (title: string) => post(`/units/${unitId}/topics`, { title, parent_id: topic.id }),
    "Couldn't add the subtopic",
  );
  const delSub = useStructureMutation((id: number) => del(`/topics/${id}`), "Couldn't delete the subtopic");

  const otherUnits = (units ?? []).filter((u) => u.id !== unitId);

  return (
    <li className="px-4 py-2.5">
      <div className="flex items-start gap-2">
        <div className="pt-0.5">
          <StatusMenu topicId={topic.id} status={topic.status} />
        </div>
        <div className="min-w-0 flex-1">
          {editing ? (
            <InlineEdit
              value={topic.title}
              editing
              label="Topic title"
              saving={rename.isPending}
              onCancel={() => setEditing(false)}
              onSave={(v) => rename.mutate(v)}
            />
          ) : (
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <Link to={`/app/topics/${topic.id}`} className="text-sm font-medium leading-snug hover:text-violet-ink hover:underline">
                {topic.title}
              </Link>
              {!!topic.is_important && <Star className="size-3.5 fill-current text-amber" aria-label="Important" />}
              {topic.revision_due && (
                <span className="inline-flex items-center gap-0.5 text-[11px] text-amber">
                  <RotateCcw className="size-3" /> revision due
                </span>
              )}
              {topic.material_count > 0 && (
                <span className="inline-flex items-center gap-0.5 text-[11px] text-muted-foreground">
                  <FileText className="size-3" /> {topic.material_count}
                </span>
              )}
            </div>
          )}
          {topic.subtopics.length > 0 && (
            <ul className="mt-1 flex flex-wrap gap-1.5">
              {topic.subtopics.map((s) => (
                <li key={s.id} className="group inline-flex items-center gap-0.5 rounded-md bg-surface-2 py-0.5 pl-1.5 pr-0.5 text-xs text-muted-foreground">
                  {s.title}
                  <button
                    type="button"
                    aria-label={`Remove subtopic ${s.title}`}
                    onClick={() => delSub.mutate(s.id)}
                    className="grid size-4 place-items-center rounded opacity-60 hover:bg-muted hover:opacity-100"
                  >
                    <X className="size-3" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          {addingSub && (
            <div className="mt-2 flex items-center gap-1.5">
              <CornerDownRight className="size-4 shrink-0 text-muted-foreground" />
              <AddInline
                className="flex-1"
                placeholder="Subtopic title"
                label="Add"
                autoFocus
                pending={addSub.isPending}
                onAdd={(title) => addSub.mutateAsync(title)}
                onCancel={() => setAddingSub(false)}
              />
            </div>
          )}
        </div>
        <div className="flex shrink-0 items-center">
          <span className="hidden sm:inline-flex">
            <MoveButtons label={topic.title} first={first} last={last} disabled={reordering} onUp={() => onMove(-1)} onDown={() => onMove(1)} />
          </span>
          <Menu
            trigger={
              <IconButton label={`More actions for ${topic.title}`} size="icon-sm">
                <MoreHorizontal />
              </IconButton>
            }
            items={[
              { label: "Rename", icon: <Pencil />, onSelect: () => setEditing(true) },
              { label: "Add subtopic", icon: <ListPlus />, onSelect: () => setAddingSub(true) },
              { label: topic.is_important ? "Unmark important" : "Mark important", icon: <Star />, onSelect: () => important.mutate(undefined) },
              ...(otherUnits.length ? [{ label: "Move to unit…", icon: <FolderInput />, onSelect: () => setMoving(true) }] : []),
              ...(!first ? [{ label: "Move up", icon: <CornerDownRight className="rotate-180" />, onSelect: () => onMove(-1) }] : []),
              ...(!last ? [{ label: "Move down", icon: <CornerDownRight />, onSelect: () => onMove(1) }] : []),
              "separator" as const,
              { label: "Delete topic", icon: <Trash2 />, danger: true, onSelect: () => setConfirmDelete(true) },
            ]}
          />
        </div>
      </div>

      <ConfirmModal
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={`Delete "${topic.title}"?`}
        description="Its subtopics, progress, revision schedule and generated lessons are removed too. Materials attached to it stay in the unit."
        onConfirm={() => remove.mutateAsync(undefined)}
      />
      <Modal
        open={moving}
        onOpenChange={setMoving}
        title="Move topic"
        description={`Move "${topic.title}" to another unit of this subject.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setMoving(false)}>
              Cancel
            </Button>
            <Button disabled={!target} loading={move.isPending} onClick={() => move.mutate(Number(target))}>
              Move
            </Button>
          </>
        }
      >
        <Select
          aria-label="Target unit"
          value={target}
          onValueChange={setTarget}
          placeholder="Choose a unit"
          options={otherUnits.map((u) => ({ value: String(u.id), label: u.title }))}
        />
      </Modal>
    </li>
  );
}

export { useStructureMutation };
