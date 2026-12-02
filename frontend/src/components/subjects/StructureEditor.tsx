import { ArrowDown, ArrowUp, CornerDownRight, FolderInput, MoreHorizontal, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";

import { Button, IconButton } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";
import { Menu } from "@/components/ui/Popups";
import type { DraftUnit } from "@/lib/api";

/* Draft state with stable keys so React doesn't lose focus while editing. */
export interface EdTopic {
  key: string;
  title: string;
  subtopics: string[];
}
export interface EdUnit {
  key: string;
  title: string;
  description: string;
  hours: string;
  topics: EdTopic[];
}

let seq = 0;
const k = () => `k${++seq}`;

export function toEditable(units: DraftUnit[]): EdUnit[] {
  return units.map((u) => ({
    key: k(),
    title: u.title,
    description: u.description ?? "",
    hours: u.hours != null ? String(u.hours) : "",
    topics: u.topics.map((t) => ({ key: k(), title: t.title, subtopics: [...t.subtopics] })),
  }));
}

export function fromEditable(units: EdUnit[]): DraftUnit[] {
  return units
    .filter((u) => u.title.trim())
    .map((u) => {
      const h = Number(u.hours);
      return {
        title: u.title.trim(),
        description: u.description.trim(),
        hours: u.hours.trim() && !isNaN(h) && h >= 0 ? h : null,
        topics: u.topics
          .filter((t) => t.title.trim())
          .map((t) => ({ title: t.title.trim(), subtopics: t.subtopics.map((s) => s.trim()).filter(Boolean) })),
      };
    });
}

export function editorProblems(units: EdUnit[]) {
  const problems: string[] = [];
  if (!units.some((u) => u.title.trim())) problems.push("Add at least one unit.");
  units.forEach((u, i) => {
    if (!u.title.trim()) problems.push(`Unit ${i + 1} needs a title (or delete it).`);
    if (u.hours.trim() && (isNaN(Number(u.hours)) || Number(u.hours) < 0 || Number(u.hours) > 200)) problems.push(`Unit ${i + 1}: hours must be a number.`);
  });
  return problems;
}

function move<T>(list: T[], i: number, j: number) {
  if (j < 0 || j >= list.length) return list;
  const c = list.slice();
  const [x] = c.splice(i, 1);
  c.splice(j, 0, x);
  return c;
}

/** Full editor for a draft Unit -> Topic -> Subtopic structure (nothing is saved until the parent applies it). */
export function StructureEditor({ units, onChange }: { units: EdUnit[]; onChange: (u: EdUnit[]) => void }) {
  const setUnit = (i: number, patch: Partial<EdUnit>) => onChange(units.map((u, j) => (j === i ? { ...u, ...patch } : u)));
  const setTopics = (i: number, topics: EdTopic[]) => setUnit(i, { topics });

  const totalTopics = units.reduce((n, u) => n + u.topics.length, 0);

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">
        {units.length} unit{units.length === 1 ? "" : "s"} · {totalTopics} topic{totalTopics === 1 ? "" : "s"}. Correct anything the parser got wrong before saving.
      </p>
      {units.map((u, i) => (
        <Card key={u.key}>
          <div className="space-y-2 border-b border-border px-4 py-3">
            <div className="flex items-center gap-2">
              <span className="shrink-0 text-xs font-semibold text-muted-foreground">Unit {i + 1}</span>
              <Input
                aria-label={`Unit ${i + 1} title`}
                value={u.title}
                maxLength={200}
                placeholder="Unit title"
                onChange={(e) => setUnit(i, { title: e.target.value })}
                wrapperClassName="flex-1 min-w-0"
                className="h-8 font-medium"
                aria-invalid={!u.title.trim() || undefined}
              />
              <Input
                aria-label={`Unit ${i + 1} hours`}
                value={u.hours}
                placeholder="Hours"
                inputMode="decimal"
                onChange={(e) => setUnit(i, { hours: e.target.value })}
                wrapperClassName="w-20 shrink-0 hidden sm:block"
                className="h-8"
              />
              <IconButton label={`Move unit ${i + 1} up`} size="icon-sm" disabled={i === 0} onClick={() => onChange(move(units, i, i - 1))}>
                <ArrowUp />
              </IconButton>
              <IconButton label={`Move unit ${i + 1} down`} size="icon-sm" disabled={i === units.length - 1} onClick={() => onChange(move(units, i, i + 1))}>
                <ArrowDown />
              </IconButton>
              <IconButton label={`Delete unit ${i + 1}`} size="icon-sm" onClick={() => onChange(units.filter((_, j) => j !== i))}>
                <Trash2 />
              </IconButton>
            </div>
            <textarea
              aria-label={`Unit ${i + 1} description`}
              value={u.description}
              onChange={(e) => setUnit(i, { description: e.target.value })}
              rows={u.description ? 2 : 1}
              maxLength={4000}
              placeholder="Description (optional)"
              className="field w-full resize-y px-3 py-1.5 text-xs text-muted-foreground outline-none"
            />
          </div>
          <ul className="divide-y divide-border">
            {u.topics.map((t, ti) => (
              <TopicEditor
                key={t.key}
                topic={t}
                label={`topic ${ti + 1} of unit ${i + 1}`}
                first={ti === 0}
                last={ti === u.topics.length - 1}
                otherUnits={units.map((x, xi) => ({ index: xi, title: x.title || `Unit ${xi + 1}` })).filter((x) => x.index !== i)}
                onChange={(nt) => setTopics(i, u.topics.map((x, j) => (j === ti ? nt : x)))}
                onDelete={() => setTopics(i, u.topics.filter((_, j) => j !== ti))}
                onMove={(d) => setTopics(i, move(u.topics, ti, ti + d))}
                onMoveToUnit={(target) =>
                  onChange(
                    units.map((x, xi) =>
                      xi === i ? { ...x, topics: x.topics.filter((_, j) => j !== ti) } : xi === target ? { ...x, topics: [...x.topics, t] } : x,
                    ),
                  )
                }
              />
            ))}
          </ul>
          <div className="border-t border-border px-4 py-2">
            <Button variant="ghost" size="sm" onClick={() => setTopics(i, [...u.topics, { key: k(), title: "", subtopics: [] }])}>
              <Plus /> Add topic
            </Button>
          </div>
        </Card>
      ))}
      <Button variant="secondary" onClick={() => onChange([...units, { key: k(), title: "", description: "", hours: "", topics: [] }])}>
        <Plus /> Add unit
      </Button>
    </div>
  );
}

function TopicEditor({
  topic,
  label,
  first,
  last,
  otherUnits,
  onChange,
  onDelete,
  onMove,
  onMoveToUnit,
}: {
  topic: EdTopic;
  label: string;
  first: boolean;
  last: boolean;
  otherUnits: { index: number; title: string }[];
  onChange: (t: EdTopic) => void;
  onDelete: () => void;
  onMove: (d: number) => void;
  onMoveToUnit: (unitIndex: number) => void;
}) {
  const [sub, setSub] = useState("");
  const addSub = () => {
    const parts = sub.split(/[,;]/).map((s) => s.trim()).filter(Boolean);
    if (!parts.length) return;
    onChange({ ...topic, subtopics: [...topic.subtopics, ...parts] });
    setSub("");
  };
  return (
    <li className="space-y-1.5 px-4 py-2.5">
      <div className="flex items-center gap-1.5">
        <Input
          aria-label={`Title of ${label}`}
          value={topic.title}
          maxLength={200}
          placeholder="Topic title"
          autoFocus={!topic.title}
          onChange={(e) => onChange({ ...topic, title: e.target.value })}
          wrapperClassName="flex-1 min-w-0"
          className="h-8"
        />
        <span className="hidden sm:inline-flex">
          <IconButton label={`Move ${label} up`} size="icon-sm" disabled={first} onClick={() => onMove(-1)}>
            <ArrowUp />
          </IconButton>
          <IconButton label={`Move ${label} down`} size="icon-sm" disabled={last} onClick={() => onMove(1)}>
            <ArrowDown />
          </IconButton>
        </span>
        <Menu
          trigger={
            <IconButton label={`More actions for ${label}`} size="icon-sm">
              <MoreHorizontal />
            </IconButton>
          }
          items={[
            ...(!first ? [{ label: "Move up", icon: <ArrowUp />, onSelect: () => onMove(-1) }] : []),
            ...(!last ? [{ label: "Move down", icon: <ArrowDown />, onSelect: () => onMove(1) }] : []),
            ...otherUnits.map((u) => ({
              label: `Move to ${u.title.length > 30 ? u.title.slice(0, 30) + "…" : u.title}`,
              icon: <FolderInput />,
              onSelect: () => onMoveToUnit(u.index),
            })),
            "separator" as const,
            { label: "Delete topic", icon: <Trash2 />, danger: true, onSelect: onDelete },
          ]}
        />
      </div>
      <div className="flex flex-wrap items-center gap-1.5 pl-1">
        <CornerDownRight className="size-3.5 text-muted-foreground" aria-hidden />
        {topic.subtopics.map((s, si) => (
          <span key={si} className="inline-flex items-center gap-0.5 rounded-md bg-surface-2 py-0.5 pl-1.5 pr-0.5 text-xs text-muted-foreground">
            {s}
            <button
              type="button"
              aria-label={`Remove subtopic ${s}`}
              className="grid size-4 place-items-center rounded hover:bg-muted"
              onClick={() => onChange({ ...topic, subtopics: topic.subtopics.filter((_, j) => j !== si) })}
            >
              <X className="size-3" />
            </button>
          </span>
        ))}
        <input
          aria-label={`Add subtopics to ${label}`}
          value={sub}
          onChange={(e) => setSub(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              addSub();
            }
          }}
          onBlur={addSub}
          placeholder="+ subtopic (Enter; commas for several)"
          className="min-w-[12rem] flex-1 bg-transparent py-0.5 text-xs outline-none placeholder:text-muted-foreground/70"
        />
      </div>
    </li>
  );
}
