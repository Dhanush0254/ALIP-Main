import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { TimetableReview } from "@/components/semester/TimetableReview";
import { useBreadcrumb } from "@/components/ui/AppShell";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/Feedback";
import { PageHeader } from "@/components/ui/Layout";
import { get, type SemesterDetail } from "@/lib/api";
import { keys } from "@/lib/queries";

export default function TimetableImport() {
  useBreadcrumb("Import timetable");
  const navigate = useNavigate();
  const current = useQuery({ queryKey: keys.currentSemester, queryFn: () => get<SemesterDetail | null>("/semesters/current") });

  if (current.isPending) return <Skeleton className="h-64" />;
  if (current.isError) return <ErrorState error={current.error} onRetry={() => current.refetch()} />;
  if (!current.data)
    return (
      <EmptyState
        icon={<CalendarDays />}
        title="Create a semester first"
        description="A timetable belongs to a semester."
        action={
          <Button asChild>
            <Link to="/app/setup">Start semester setup</Link>
          </Button>
        }
      />
    );

  return (
    <>
      <PageHeader
        eyebrow={current.data.name}
        title="Import timetable"
        description="Upload your college timetable. ALIP reads the days, timings, subjects, labs and breaks, then lets you correct everything before saving."
        actions={
          <Button variant="ghost" size="sm" asChild>
            <Link to="/app/semester">
              <ArrowLeft /> Back to semester
            </Link>
          </Button>
        }
      />
      <TimetableReview
        semesterId={current.data.id}
        hasExisting={current.data.timetable.length > 0}
        onSaved={() => navigate("/app/semester")}
      />
    </>
  );
}
