import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router";

import { AppShell } from "@/components/ui/AppShell";
import { FullPageLoader } from "@/components/ui/Feedback";
import { useAuth } from "@/lib/auth";

const Landing = lazy(() => import("@/pages/Landing"));
const Login = lazy(() => import("@/pages/Login"));
const Register = lazy(() => import("@/pages/Register"));
const NotFound = lazy(() => import("@/pages/NotFound"));

const Dashboard = lazy(() => import("@/pages/Dashboard"));
const Setup = lazy(() => import("@/pages/Setup"));
const Semester = lazy(() => import("@/pages/Semester"));
const TimetableImport = lazy(() => import("@/pages/TimetableImport"));
const Subjects = lazy(() => import("@/pages/Subjects"));
const SubjectWorkspace = lazy(() => import("@/pages/SubjectWorkspace"));
const SyllabusImport = lazy(() => import("@/pages/SyllabusImport"));
const UnitWorkspace = lazy(() => import("@/pages/UnitWorkspace"));
const TopicLearning = lazy(() => import("@/pages/TopicLearning"));
const Planner = lazy(() => import("@/pages/Planner"));
const Revision = lazy(() => import("@/pages/Revision"));
const Progress = lazy(() => import("@/pages/Progress"));
const Tutor = lazy(() => import("@/pages/Tutor"));
const Settings = lazy(() => import("@/pages/Settings"));

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullPageLoader />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}

/** Sign in / register pages: once there is a user, move on (back to where they came from, or to setup for new accounts). */
function PublicOnly({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <FullPageLoader />;
  if (user) {
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from ?? (location.pathname === "/register" ? "/app/setup" : "/app")} replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <Suspense fallback={<FullPageLoader />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
        <Route path="/register" element={<PublicOnly><Register /></PublicOnly>} />
        <Route path="/app" element={<RequireAuth><AppShell /></RequireAuth>}>
          <Route index element={<Dashboard />} />
          <Route path="setup" element={<Setup />} />
          <Route path="semester" element={<Semester />} />
          <Route path="semester/timetable/import" element={<TimetableImport />} />
          <Route path="subjects" element={<Subjects />} />
          <Route path="subjects/:subjectId" element={<SubjectWorkspace />} />
          <Route path="subjects/:subjectId/syllabus" element={<SyllabusImport />} />
          <Route path="units/:unitId" element={<UnitWorkspace />} />
          <Route path="topics/:topicId" element={<TopicLearning />} />
          <Route path="planner" element={<Planner />} />
          <Route path="revision" element={<Revision />} />
          <Route path="progress" element={<Progress />} />
          <Route path="tutor" element={<Tutor />} />
          <Route path="settings" element={<Settings />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
