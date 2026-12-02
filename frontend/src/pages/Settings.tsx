import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, Cpu, KeyRound, Monitor, Moon, Plus, Sun, Trash2, User } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router";

import { CellInput, NativeSelect } from "@/components/semester/fields";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ErrorState, Skeleton } from "@/components/ui/Feedback";
import { FormField, Input, PasswordInput } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/Layout";
import { Segmented } from "@/components/ui/Toggles";
import { toast } from "@/components/ui/Toast";
import { DAYS, errorMessage, get, patch, post, put, type Health, type Preferences, type User as UserT } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { invalidateLearning } from "@/lib/hooks";
import { keys } from "@/lib/queries";
import { useTheme, type Theme } from "@/lib/theme";

export default function Settings() {
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Settings" description="Your profile, study preferences and how ALIP plans your days." />
      <div className="space-y-6">
        <ProfileCard />
        <PreferencesCard />
        <AcademicCard />
        <AppearanceCard />
        <PasswordCard />
        <AiStatusCard />
      </div>
    </div>
  );
}

/* ---------------------------------------------------------------- profile */

function ProfileCard() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [name, setName] = useState(user?.display_name ?? "");
  useEffect(() => setName(user?.display_name ?? ""), [user?.display_name]);
  const save = useMutation({
    mutationFn: () => patch<UserT>("/auth/profile", { display_name: name.trim(), interests: user?.interests ?? "" }),
    onSuccess: (u) => {
      qc.setQueryData(keys.me, u);
      void qc.invalidateQueries({ queryKey: keys.dashboard });
      toast.success("Profile saved");
    },
    onError: (e) => toast.error("Couldn't save your profile", { description: errorMessage(e) }),
  });
  return (
    <Card>
      <CardHeader icon={<User />} title="Profile" description={`Signed in as @${user?.username ?? ""}`} />
      <CardBody>
        <form
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <FormField label="Display name" hint="Shown on your dashboard." className="flex-1">
            {(p) => <Input {...p} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} placeholder="Your name" />}
          </FormField>
          <Button type="submit" loading={save.isPending} disabled={name.trim() === (user?.display_name ?? "")}>
            Save
          </Button>
        </form>
      </CardBody>
    </Card>
  );
}

/* ------------------------------------------------------------ preferences */

const TIMES: { value: Preferences["preferred_time"]; label: string }[] = [
  { value: "morning", label: "Morning" },
  { value: "afternoon", label: "Afternoon" },
  { value: "evening", label: "Evening" },
  { value: "night", label: "Night" },
];

function PreferencesCard() {
  const qc = useQueryClient();
  const prefs = useQuery({ queryKey: keys.preferences, queryFn: () => get<Preferences>("/preferences") });
  const [v, setV] = useState<Preferences | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    if (prefs.data) setV(prefs.data);
  }, [prefs.data]);

  const save = useMutation({
    mutationFn: (body: Preferences) =>
      put<Preferences>("/preferences", {
        weekday_minutes: body.weekday_minutes,
        preferred_time: body.preferred_time,
        session_minutes: body.session_minutes,
        max_tasks: body.max_tasks,
        revision_intervals: body.revision_intervals,
        goal: body.goal,
      }),
    onSuccess: (p) => {
      qc.setQueryData(keys.preferences, p);
      invalidateLearning(qc);
      toast.success("Study preferences saved", { description: "Future plans use the new settings. Re-plan today from the planner to apply them now." });
    },
    onError: (e) => setErr(errorMessage(e)),
  });

  if (prefs.isPending || !v)
    return prefs.isError ? <ErrorState error={prefs.error} onRetry={() => prefs.refetch()} /> : <Skeleton className="h-80" />;

  const weekly = v.weekday_minutes.reduce((a, b) => a + b, 0);

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!v) return;
    const iv = v.revision_intervals;
    if (v.weekday_minutes.some((m) => !Number.isFinite(m) || m < 0 || m > 720)) return setErr("Daily study time must be between 0 and 720 minutes.");
    if (iv.length < 2 || iv.some((d) => !Number.isInteger(d) || d < 1 || d > 180)) return setErr("Use at least two revision gaps, each 1–180 days.");
    if (iv.some((d, i) => i > 0 && d <= iv[i - 1])) return setErr("Each revision gap must be longer than the one before it.");
    setErr(null);
    save.mutate(v);
  }

  return (
    <Card>
      <CardHeader icon={<CalendarDays />} title="Study preferences" description="Your daily plan never asks for more time than you set here." />
      <CardBody>
        <form onSubmit={submit} className="space-y-6" noValidate>
          {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}

          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Study time per day (minutes)</legend>
            <div className="grid grid-cols-4 gap-2 sm:grid-cols-7">
              {DAYS.map((d, i) => (
                <label key={d} className="space-y-1 text-xs text-muted-foreground">
                  {d.slice(0, 3)}
                  <CellInput
                    type="number"
                    min={0}
                    max={720}
                    step={15}
                    aria-label={`${d} study minutes`}
                    value={v.weekday_minutes[i]}
                    onChange={(e) => {
                      const next = [...v.weekday_minutes];
                      next[i] = Number(e.target.value);
                      setV({ ...v, weekday_minutes: next });
                    }}
                  />
                </label>
              ))}
            </div>
            <p className="text-xs text-muted-foreground">
              {Math.round(weekly / 60)} h {weekly % 60} min per week. Set a day to 0 to keep it free — nothing will be planned.
            </p>
          </fieldset>

          <div className="space-y-2">
            <span className="text-sm font-medium">Preferred study time</span>
            <div>
              <Segmented label="Preferred study time" value={v.preferred_time} onChange={(t) => setV({ ...v, preferred_time: t })} options={TIMES} size="sm" />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="space-y-1.5 text-sm font-medium">
              Session length
              <NativeSelect value={v.session_minutes} onChange={(e) => setV({ ...v, session_minutes: Number(e.target.value) })}>
                {[25, 30, 45, 60, 90, 120].map((m) => <option key={m} value={m}>{m} minutes</option>)}
              </NativeSelect>
            </label>
            <label className="space-y-1.5 text-sm font-medium">
              Most tasks per day
              <NativeSelect value={v.max_tasks} onChange={(e) => setV({ ...v, max_tasks: Number(e.target.value) })}>
                {Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}</option>)}
              </NativeSelect>
            </label>
          </div>

          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Spaced revision gaps (days)</legend>
            <p className="text-xs text-muted-foreground">
              When you mark a topic as understood, its first revision is due after the first gap. Each time you recall it well it moves to the next,
              longer gap; recalling it easily skips one; struggling brings it back the next day.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              {v.revision_intervals.map((d, i) => (
                <div key={i} className="flex items-center gap-1">
                  {i > 0 && <span className="text-muted-foreground">→</span>}
                  <CellInput
                    type="number"
                    min={1}
                    max={180}
                    aria-label={`Revision gap ${i + 1} in days`}
                    className="w-16"
                    value={d}
                    onChange={(e) => {
                      const next = [...v.revision_intervals];
                      next[i] = Number(e.target.value);
                      setV({ ...v, revision_intervals: next });
                    }}
                  />
                  {v.revision_intervals.length > 2 && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Remove gap ${i + 1}`}
                      onClick={() => setV({ ...v, revision_intervals: v.revision_intervals.filter((_, j) => j !== i) })}
                    >
                      <Trash2 />
                    </Button>
                  )}
                </div>
              ))}
              {v.revision_intervals.length < 8 && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setV({ ...v, revision_intervals: [...v.revision_intervals, Math.min(180, (v.revision_intervals.at(-1) ?? 15) * 2)] })}
                >
                  <Plus /> Add gap
                </Button>
              )}
              <Button type="button" variant="link" size="sm" onClick={() => setV({ ...v, revision_intervals: [1, 3, 7, 14, 30] })}>
                Reset to 1, 3, 7, 14, 30
              </Button>
            </div>
          </fieldset>

          <FormField label="Study goal (optional)" hint="For example: Finish Unit 3 of every subject before the mid-terms.">
            {(p) => <Input {...p} value={v.goal} maxLength={300} onChange={(e) => setV({ ...v, goal: e.target.value })} />}
          </FormField>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => prefs.data && setV(prefs.data)}>Discard changes</Button>
            <Button type="submit" loading={save.isPending}>Save preferences</Button>
          </div>
        </form>
      </CardBody>
    </Card>
  );
}

/* --------------------------------------------------------------- academic */

function AcademicCard() {
  return (
    <Card>
      <CardHeader icon={<CalendarDays />} title="Academic configuration" description="Semesters, timetable, exam dates and subjects." />
      <CardBody className="flex flex-wrap gap-2">
        <Button variant="secondary" size="sm" asChild><Link to="/app/semester">Manage semester & exams</Link></Button>
        <Button variant="secondary" size="sm" asChild><Link to="/app/semester/timetable/import">Import timetable</Link></Button>
        <Button variant="secondary" size="sm" asChild><Link to="/app/subjects">Manage subjects</Link></Button>
        <Button variant="ghost" size="sm" asChild><Link to="/app/setup">Re-run setup</Link></Button>
      </CardBody>
    </Card>
  );
}

/* ------------------------------------------------------------- appearance */

function AppearanceCard() {
  const { theme, setTheme } = useTheme();
  return (
    <Card>
      <CardHeader icon={<Monitor />} title="Appearance" />
      <CardBody>
        <Segmented<Theme>
          label="Theme"
          value={theme}
          onChange={setTheme}
          options={[
            { value: "light", label: "Light", icon: <Sun className="size-4" /> },
            { value: "dark", label: "Dark", icon: <Moon className="size-4" /> },
            { value: "system", label: "System", icon: <Monitor className="size-4" /> },
          ]}
        />
      </CardBody>
    </Card>
  );
}

/* --------------------------------------------------------------- password */

function PasswordCard() {
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => post("/auth/password", { current_password: cur, new_password: next }),
    onSuccess: () => {
      toast.success("Password changed");
      setCur("");
      setNext("");
      setConfirm("");
      setErr(null);
    },
    onError: (e) => setErr(errorMessage(e)),
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    if (next.length < 8 || !/[A-Za-z]/.test(next) || !/\d/.test(next)) return setErr("Use at least 8 characters with a letter and a number.");
    if (next !== confirm) return setErr("The new passwords don't match.");
    setErr(null);
    save.mutate();
  }
  return (
    <Card>
      <CardHeader icon={<KeyRound />} title="Change password" />
      <CardBody>
        <form onSubmit={submit} className="space-y-4" noValidate>
          {err && <p role="alert" className="rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger">{err}</p>}
          <FormField label="Current password">
            {(p) => <PasswordInput {...p} autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} />}
          </FormField>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField label="New password" hint="8+ characters, with a letter and a number">
              {(p) => <PasswordInput {...p} autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />}
            </FormField>
            <FormField label="Confirm new password">
              {(p) => <PasswordInput {...p} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}
            </FormField>
          </div>
          <div className="flex justify-end">
            <Button type="submit" loading={save.isPending} disabled={!cur || !next || !confirm}>Update password</Button>
          </div>
        </form>
      </CardBody>
    </Card>
  );
}

/* -------------------------------------------------------------- AI status */

function AiStatusCard() {
  const health = useQuery({ queryKey: keys.health, queryFn: () => get<Health>("/health") });
  return (
    <Card>
      <CardHeader icon={<Cpu />} title="AI and document reading" />
      <CardBody className="space-y-2 text-sm">
        {health.isPending && <Skeleton className="h-10" />}
        {health.isError && <p className="text-danger">{errorMessage(health.error)}</p>}
        {health.data && (
          <>
            <p>
              <span className="font-medium">Language model: </span>
              {health.data.llm_enabled ? (
                <>On{health.data.model ? ` (${health.data.model})` : ""}. Lessons and tutor answers are written by AI from your notes, and anything beyond your notes is labelled.</>
              ) : (
                <>Off (offline mode). Lessons, resources and tutor answers are assembled directly from sentences in your own notes — nothing is invented, but explanations are less fluent. The administrator can enable AI by setting an API key on the server.</>
              )}
            </p>
            <p>
              <span className="font-medium">Reading scans and photos (OCR): </span>
              {health.data.ocr_enabled ? "Available." : "Not available on this server — upload typed PDFs or Word files for best results."}
            </p>
          </>
        )}
      </CardBody>
    </Card>
  );
}
