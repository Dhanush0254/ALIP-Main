import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Trash2 } from "lucide-react";

import { Markdown } from "@/components/study/Markdown";
import { IconButton } from "@/components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { ConfirmModal } from "@/components/ui/Overlay";
import { toast } from "@/components/ui/Toast";
import { del, errorMessage, get, type SavedNote } from "@/lib/api";
import { keys } from "@/lib/queries";
import { timeAgo } from "@/lib/utils";

export function SavedList({ topicId }: { topicId: number }) {
  const qc = useQueryClient();
  const saved = useQuery({ queryKey: keys.saved(topicId), queryFn: () => get<SavedNote[]>(`/topics/${topicId}/saved`) });
  const remove = useMutation({
    mutationFn: (id: number) => del(`/saved/${id}`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.saved(topicId) });
      void qc.invalidateQueries({ queryKey: keys.topic(topicId) });
      void qc.invalidateQueries({ queryKey: keys.allSaved });
    },
    onError: (e) => toast.error("Couldn't delete", { description: errorMessage(e) }),
  });

  if (saved.isPending) return <Skeleton className="h-24" />;
  if (saved.isError) return <ErrorState error={saved.error} onRetry={() => saved.refetch()} />;
  if (!saved.data.length)
    return (
      <EmptyState
        icon={<Bookmark />}
        title="Nothing saved yet"
        description="Use Save on any lesson section to keep important explanations here for revision."
      />
    );
  return (
    <ul className="max-w-[75ch] space-y-3">
      {saved.data.map((n) => (
        <li key={n.id} className="surface rounded-xl">
          <details className="group">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-3">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{n.title}</p>
                <p className="text-xs text-muted-foreground">Saved {timeAgo(n.created_at)}</p>
              </div>
              <span className="text-xs text-muted-foreground group-open:hidden">Show</span>
              <span className="hidden text-xs text-muted-foreground group-open:inline">Hide</span>
            </summary>
            <div className="border-t border-border px-5 py-4">
              <Markdown text={n.content} />
              <div className="mt-3 flex justify-end">
                <ConfirmModal
                  trigger={<IconButton label={`Delete ${n.title}`} size="icon-sm"><Trash2 /></IconButton>}
                  title="Delete this saved explanation?"
                  description={`"${n.title}" will be removed.`}
                  confirmLabel="Delete"
                  onConfirm={() => remove.mutateAsync(n.id)}
                />
              </div>
            </div>
          </details>
        </li>
      ))}
    </ul>
  );
}
