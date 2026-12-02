import {
  ArrowRight,
  BarChart3,
  BookOpen,
  CalendarDays,
  CalendarRange,
  FileText,
  GraduationCap,
  ListTree,
  MessageSquareText,
  RotateCcw,
} from "lucide-react";
import { Link } from "react-router";

import { Logo } from "@/components/brand/Logo";
import { ThemeToggle } from "@/components/ui/AppShell";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/lib/auth";

const FLOW = [
  { icon: CalendarDays, title: "Timetable & semester", text: "Upload your college timetable. Subjects, days, timings and labs are read into a structured weekly schedule you can correct." },
  { icon: ListTree, title: "Syllabus → units → topics", text: "Upload each subject's syllabus and get an editable Unit → Topic → Subtopic outline. Reorder, rename and add anything that was missed." },
  { icon: FileText, title: "Notes in the right place", text: "Attach notes, scans and photos to a subject, unit or topic. Text is extracted (with OCR for scans) and indexed per topic." },
  { icon: GraduationCap, title: "Learn topic by topic", text: "Each topic has its own study page: objectives, an explanation built from your notes at the level you choose, and practice." },
  { icon: MessageSquareText, title: "A tutor that knows where you are", text: "Ask doubts without restating the subject. Answers come from your notes first; anything beyond them is clearly labelled." },
  { icon: RotateCcw, title: "Revision on a schedule", text: "Topics you understood come back for revision at growing intervals; confusing ones come back sooner. You always see why." },
  { icon: CalendarRange, title: "A realistic daily plan", text: "Each day ALIP suggests what to study within the time you have, weighing exams, unfinished and confusing topics." },
  { icon: BarChart3, title: "Honest progress", text: "Progress comes from what you actually did and marked. Opening a topic never counts as mastering it." },
];

export default function Landing() {
  const { user } = useAuth();
  return (
    <div className="min-h-dvh bg-background">
      <header className="sticky top-0 z-30 border-b border-border bg-[color-mix(in_srgb,var(--background)_92%,transparent)] backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-6xl items-center gap-2 px-4 sm:px-6">
          <Link to="/" aria-label="ALIP home">
            <Logo />
          </Link>
          <nav aria-label="Page sections" className="ml-6 hidden items-center gap-5 text-sm text-muted-foreground md:flex">
            <a href="#how" className="hover:text-foreground">How it works</a>
          </nav>
          <div className="ml-auto flex items-center gap-1.5">
            <ThemeToggle />
            {user ? (
              <Button size="sm" asChild>
                <Link to="/app">Open ALIP</Link>
              </Button>
            ) : (
              <>
                <Button variant="ghost" size="sm" asChild>
                  <Link to="/login">Sign in</Link>
                </Button>
                <Button size="sm" asChild>
                  <Link to="/register">Get started</Link>
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-4 pb-14 pt-14 sm:px-6 sm:pt-20">
          <div className="max-w-2xl space-y-5">
            <p className="text-sm font-medium text-violet-ink">Adaptive Learning Intelligence Platform for B.Tech students</p>
            <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">
              Know what to study today — organised around your own semester.
            </h1>
            <p className="text-base text-muted-foreground">
              ALIP turns your timetable, syllabus and notes into a structured course for every subject, teaches each topic from your own material,
              schedules revision and builds a daily plan that fits the time you actually have.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button size="lg" asChild>
                <Link to={user ? "/app" : "/register"}>
                  {user ? "Go to today's plan" : "Set up my semester"} <ArrowRight />
                </Link>
              </Button>
              {!user && (
                <Button size="lg" variant="secondary" asChild>
                  <Link to="/login">I have an account</Link>
                </Button>
              )}
            </div>
          </div>

          <ol aria-label="The ALIP workflow" className="mt-10 flex flex-wrap items-center gap-x-2 gap-y-2 text-sm text-muted-foreground">
            {["Timetable", "Semester", "Subjects", "Syllabus", "Units & topics", "Notes", "Learning", "Tutor", "Progress", "Revision", "Daily plan"].map((s, i, a) => (
              <li key={s} className="flex items-center gap-2">
                <span className="rounded-md border border-border bg-surface px-2 py-1 text-foreground">{s}</span>
                {i < a.length - 1 && <ArrowRight className="size-3.5" aria-hidden />}
              </li>
            ))}
          </ol>
        </section>

        <section id="how" className="border-t border-border bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <h2 className="text-xl font-semibold">How it works</h2>
            <p className="mt-1 max-w-2xl text-sm text-muted-foreground">One workflow from the first day of the semester to the last exam.</p>
            <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {FLOW.map(({ icon: Icon, title, text }) => (
                <div key={title} className="space-y-2">
                  <span className="grid size-9 place-items-center rounded-lg bg-primary-soft text-violet-ink">
                    <Icon className="size-4" />
                  </span>
                  <h3 className="text-sm font-semibold">{title}</h3>
                  <p className="text-sm text-muted-foreground">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
          <div className="flex flex-col gap-4 rounded-xl border border-border bg-surface p-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <BookOpen className="mt-0.5 size-5 shrink-0 text-violet-ink" />
              <div>
                <h2 className="font-semibold">Your notes stay the source of truth</h2>
                <p className="text-sm text-muted-foreground">
                  Explanations, flashcards and answers are grounded in what you upload, and each one shows where it came from.
                </p>
              </div>
            </div>
            <Button asChild>
              <Link to={user ? "/app" : "/register"}>{user ? "Open ALIP" : "Create a free account"}</Link>
            </Button>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-6 text-xs text-muted-foreground sm:px-6">
          <span>ALIP — Adaptive Learning Intelligence Platform</span>
          <span>B.Tech final-year project</span>
        </div>
      </footer>
    </div>
  );
}
