import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Pencil } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";

import { ProgressSummary } from "@/components/subjects/common";
import { TopicList } from "@/components/subjects/TopicList";
import { MaterialList, MaterialUploader } from "@/components/study/Materials";
import { TutorPanel } from "@/components/study/TutorPanel";
import { useBreadcrumb } from "@/components/ui/AppShell";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ErrorState, Skeleton } from "@/components/ui/Feedback";
import { FormField, Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Overlay";
import { Switch } from "@/components/ui/Toggles";
import { toast } from "@/components/ui/Toast";
import { errorMessage, get, localToday, patch, type UnitDetail } from "@/lib/api";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";

export default function UnitWorkspace() {
  const { unitId } = useParams();
  const id = Number(unitId);
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState({ title: "", description: "", hours: "" });
  const [withTopics, setWithTopics] = useState(false);

  const unit = useQuery({
    queryKey: keys.unit(id),
    queryFn: () => get<UnitDetail>(`/units/${id}`, { date: localToday() }),
    enabled: Number.isFinite(id),
  });
  useBreadcrumb(unit.data?.title);

  const save = useMutation({
    mutationFn: () =>
      patch(`/units/${id}`, {
        title: form.title.trim(),
        description: form.description.trim(),
        hours: form.hours.trim() === "" ? null : Number(form.hours),
      }),
    onSuccess: () => {
      invalidateLearning(qc);
      setEditing(false);
      toast.success("Unit updated");
    },
    onError: (e) => toast.error("Couldn't update the unit", { description: errorMessage(e) }),
  });

  if (unit.isPending)
    return (
      <div className="space-y-4">
        <Skeleton className="h-24" />
        <Skeleton className="h-64" />
      </div>
    );
  if (unit.isError) return <ErrorState error={unit.error} onRetry={() => unit.refetch()} />;
  const u = unit.data;
  const hoursBad = form.hours.trim() !== "" && (isNaN(Number(form.hours)) || Number(form.hours) < 0 || Number(form.hours) > 200);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="inline-block size-2.5 rounded-full" style={{ background: u.subject.color || "var(--primary-base)" }} />
            <Link to={`/app/subjects/${u.subject.id}`} className="hover:underline">
              {u.subject.name}
            </Link>
            <span>· Unit {u.number}</span>
            {u.hours ? <span>· {u.hours} hours</span> : null}
          </div>
          <h1 className="text-xl font-semibold tracking-tight sm:text-2xl">{u.title}</h1>
          {u.description && <p className="max-w-3xl text-sm text-muted-foreground">{u.description}</p>}
        </div>
        <Button
          variant="secondary"
          onClick={() => {
            setForm({ title: u.title, description: u.description ?? "", hours: u.hours != null ? String(u.hours) : "" });
            setEditing(true);
          }}
        >
          <Pencil /> Edit unit
        </Button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        {u.prev_unit ? (
          <Button variant="ghost" size="sm" asChild>
            <Link to={`/app/units/${u.prev_unit.id}`}>
              <ArrowLeft /> <span className="max-w-[40vw] truncate">{u.prev_unit.title}</span>
            </Link>
          </Button>
        ) : (
          <span />
        )}
        {u.next_unit && (
          <Button variant="ghost" size="sm" asChild>
            <Link to={`/app/units/${u.next_unit.id}`}>
              <span className="max-w-[40vw] truncate">{u.next_unit.title}</span> <ArrowRight />
            </Link>
          </Button>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader title="Topics" description={`${u.topics.length} topic${u.topics.length === 1 ? "" : "s"} in this unit`} />
            <CardBody className="pb-3">
              <ProgressSummary progress={u.progress} />
            </CardBody>
            <div className="border-t border-border">
              <TopicList unitId={u.id} topics={u.topics} emptyText="No topics yet. Add the topics this unit covers." />
            </div>
          </Card>

          <section className="space-y-3" aria-labelledby="unit-materials">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="unit-materials" className="text-[15px] font-semibold">
                Unit materials
              </h2>
              <label className="flex items-center gap-2 text-xs text-muted-foreground">
                <Switch checked={withTopics} onCheckedChange={setWithTopics} aria-label="Include topic materials" />
                Include files attached to topics
              </label>
            </div>
            <MaterialUploader scope={{ unitId: u.id }} label={`Unit ${u.number}`} compact />
            <MaterialList
              scope={{ unitId: u.id }}
              includeChildren={withTopics}
              showContext={withTopics}
              emptyHint="Notes uploaded here are used for every topic in this unit."
            />
          </section>
        </div>

        <Card className="flex h-fit max-h-[calc(100dvh-7rem)] flex-col overflow-hidden lg:sticky lg:top-20">
          <TutorPanel context={{ unitId: u.id }} contextLabel={`Unit ${u.number} · ${u.subject.name}`} compact className="min-h-0 flex-1" />
        </Card>
      </div>

      <Modal
        open={editing}
        onOpenChange={setEditing}
        title="Edit unit"
        footer={
          <>
            <Button variant="ghost" onClick={() => setEditing(false)}>
              Cancel
            </Button>
            <Button form="unit-form" type="submit" disabled={!form.title.trim() || hoursBad} loading={save.isPending}>
              Save
            </Button>
          </>
        }
      >
        <form
          id="unit-form"
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (form.title.trim() && !hoursBad) save.mutate();
          }}
        >
          <FormField label="Title">{(p) => <Input {...p} value={form.title} maxLength={200} onChange={(e) => setForm({ ...form, title: e.target.value })} />}</FormField>
          <FormField label="Teaching hours (optional)" error={hoursBad ? "Enter a number between 0 and 200" : undefined}>
            {(p) => <Input {...p} value={form.hours} inputMode="decimal" onChange={(e) => setForm({ ...form, hours: e.target.value })} />}
          </FormField>
          <FormField label="Description (optional)">
            {(p) => (
              <textarea
                {...p}
                value={form.description}
                rows={4}
                maxLength={4000}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="field w-full px-3 py-2 text-sm outline-none"
              />
            )}
          </FormField>
        </form>
      </Modal>
    </div>
  );
}
