import axios, { AxiosError } from "axios";

const TOKEN_KEY = "alip_token";

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string) {
  try {
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // ignore storage errors in restricted browsing contexts
  }
}

export function clearAuthToken() {
  try {
    localStorage.removeItem(TOKEN_KEY);
  } catch {
    // ignore
  }
}

const configuredBackend = (import.meta.env.VITE_API_URL as string | undefined)?.trim().replace(/\/$/, "");
export const API_BASE = configuredBackend ? `${configuredBackend}/api` : "/api";

/** Same-origin `/api` in Vite dev/single-service, or `VITE_API_URL/api` when hosted separately on Render. */
export const api = axios.create({ baseURL: API_BASE, withCredentials: true });

api.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

/** Open or download an authenticated material file across both same-origin and cross-origin deployments. */
export async function openMaterialFile(id: number, filename?: string) {
  const res = await api.get<Blob>(`/materials/${id}/file`, { responseType: "blob" });
  const url = URL.createObjectURL(res.data);
  const tab = window.open(url, "_blank", "noopener");
  if (!tab) {
    const a = document.createElement("a");
    a.href = url;
    a.download = filename || `material-${id}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** Turn any thrown value into a sentence a person can act on. */
export function errorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
    if (!error.response) {
      return configuredBackend
        ? "Can't reach the backend server. If it just woke up from sleep, wait a few seconds and try again."
        : "Can't reach the server. Check that the backend is running, then try again.";
    }
    return `The server returned an error (${error.response.status}). Please try again.`;
  }
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}

export function isUnauthorized(error: unknown) {
  return error instanceof AxiosError && error.response?.status === 401;
}

/** The student's local calendar date (YYYY-MM-DD); sent as ?today= so plans match their day, not the server's. */
export function localToday(offsetDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

/* ============================================================ types ===== */

export interface User {
  id: number;
  username: string;
  display_name: string;
  interests: string;
}

export interface LoginResponse extends User {
  token?: string;
}

export type TopicStatus = "not_started" | "learning" | "understood" | "confused" | "needs_revision";
export const TOPIC_STATUSES: TopicStatus[] = ["not_started", "learning", "understood", "confused", "needs_revision"];

export interface Rollup {
  total: number;
  counts: Record<TopicStatus, number>;
  covered: number;
  understood: number;
  completion_pct: number;
}

export interface Semester {
  id: number;
  user_id: number;
  name: string;
  number: number | null;
  academic_year: string;
  start_date: string | null;
  end_date: string | null;
  is_current: number;
  archived: number;
  created_at: string;
  updated_at: string;
  subject_count: number;
  progress: Rollup;
}

export type ExamKind = "mid" | "end" | "internal" | "lab" | "assignment" | "other";
export interface Exam {
  id: number;
  semester_id: number;
  subject_id: number | null;
  subject_name?: string | null;
  title: string;
  kind: ExamKind;
  exam_date: string;
  notes: string;
  days_left?: number;
}

export type EntryKind = "class" | "lab" | "break" | "other";
export interface TimetableEntry {
  id: number;
  semester_id: number;
  subject_id: number | null;
  subject_name?: string | null;
  subject_color?: string | null;
  day: number; // 0 = Monday
  start_time: string; // HH:MM
  end_time: string;
  label: string;
  kind: EntryKind;
  room: string;
  period: number | null;
}

export interface NextExam {
  id: number;
  title: string;
  exam_date: string;
  kind: ExamKind;
  days_left: number;
}

export type SubjectKind = "theory" | "lab" | "other";
export interface SubjectCard {
  id: number;
  user_id: number;
  semester_id: number;
  name: string;
  code: string;
  credits: number | null;
  faculty: string;
  kind: SubjectKind;
  objectives: string;
  color: string;
  position: number;
  progress: Rollup;
  unit_count: number;
  material_count: number;
  has_syllabus: boolean;
  next_exam: NextExam | null;
  revision_due: number;
}

export interface SubtopicRef {
  id: number;
  title: string;
  position: number;
}

export interface TopicNode {
  id: number;
  unit_id: number;
  subject_id: number;
  parent_id: number | null;
  title: string;
  description: string;
  position: number;
  est_minutes: number | null;
  is_important: number;
  status: TopicStatus;
  revision_due_date: string | null;
  revision_due: boolean;
  material_count: number;
  subtopics: SubtopicRef[];
}

export interface UnitNode {
  id: number;
  subject_id: number;
  title: string;
  description: string;
  hours: number | null;
  position: number;
  topics: TopicNode[];
  progress: Rollup;
  material_count: number;
}

export interface SubjectDetail extends SubjectCard {
  semester: { id: number; name: string; number: number | null };
  units: UnitNode[];
  exams: Exam[];
  syllabus_documents: { id: number; name: string; status: DocStatus; status_detail: string; uploaded_at: string }[];
  classes: { day: number; start_time: string; end_time: string; kind: EntryKind; room: string }[];
}

export interface UnitDetail extends UnitNode {
  subject: { id: number; name: string; code: string; color: string; semester_id: number };
  prev_unit: { id: number; title: string } | null;
  next_unit: { id: number; title: string } | null;
  number: number;
}

export interface SemesterDetail extends Semester {
  subjects: SubjectCard[];
  exams: Exam[];
  timetable: TimetableEntry[];
}

export interface SetupStatus {
  has_semester: boolean;
  semester_id: number | null;
  timetable_entries: number;
  subjects: number;
  subjects_with_structure: number;
  materials: number;
  complete: boolean;
}

/* ---- parsing drafts (review screens) ---- */

export interface TimetableDraftEntry {
  day: number;
  start_time: string;
  end_time: string;
  label: string;
  code?: string;
  kind: EntryKind;
  room: string;
  period: number | null;
  subject_name?: string;
}
export interface DraftSubject {
  name: string;
  code: string;
  faculty: string;
  kind: SubjectKind;
}
export interface TimetableDraft {
  semester: { name?: string; number?: number; academic_year?: string; year?: string } | null;
  subjects: DraftSubject[];
  entries: TimetableDraftEntry[];
  warnings: string[];
  method: "table" | "text" | "ocr" | "llm";
}

export interface DraftTopic {
  title: string;
  subtopics: string[];
}
export interface DraftUnit {
  number?: number;
  title: string;
  description: string;
  hours: number | null;
  topics: DraftTopic[];
}
export interface SyllabusDraft {
  subject: { name?: string; code?: string; credits?: number };
  objectives: string[];
  units: DraftUnit[];
  concepts: string[];
  warnings: string[];
  method: "heuristic" | "llm";
  document_id?: number;
}

/* ---- materials ---- */

export type DocStatus = "queued" | "processing" | "ready" | "needs_ocr" | "failed";
export interface Material {
  id: number;
  user_id: number;
  filename: string;
  name: string;
  display_name: string;
  subject_id: number | null;
  unit_id: number | null;
  topic_id: number | null;
  subject_name: string | null;
  unit_title: string | null;
  topic_title: string | null;
  level: "topic" | "unit" | "subject" | "unassigned";
  kind: "material" | "syllabus";
  status: DocStatus;
  status_detail: string;
  mime: string; // file extension
  size_bytes: number;
  page_count: number;
  char_count: number;
  ocr_used: number;
  chunk_count: number;
  uploaded_at: string;
  updated_at: string;
}
export interface MaterialDetail extends Material {
  preview: { chunk_index: number; page: number | null; text: string }[];
  jobs: { status: string; message: string; ocr_used: number; started_at: string; finished_at: string | null }[];
}

/* ---- topic learning ---- */

export interface TopicProgress {
  topic_id: number;
  status: TopicStatus;
  status_source: "auto" | "manual" | "assessment" | "revision";
  status_reason: string;
  first_opened_at: string | null;
  last_opened_at: string | null;
  last_studied_at: string | null;
  understood_at: string | null;
  open_count: number;
  time_spent_sec: number;
  explanations_viewed: number;
  doubts_asked: number;
  revisions_done: number;
  assessment_correct: number;
  assessment_total: number;
  revision: {
    due_date: string;
    interval_days: number;
    step: number;
    review_count: number;
    last_rating: string | null;
    reason: string;
  } | null;
}

export interface TopicDetail {
  id: number;
  title: string;
  description: string;
  unit_id: number;
  subject_id: number;
  est_minutes: number | null;
  is_important: number;
  subtopics: SubtopicRef[];
  unit: { id: number; title: string; number: number };
  subject: { id: number; name: string; code: string; color: string; semester_id: number };
  semester: { id: number; name: string };
  progress: TopicProgress;
  prev_topic: { id: number; title: string } | null;
  next_topic: { id: number; title: string } | null;
  material_count: number;
  unit_material_count: number;
  subject_material_count: number;
  attempts: { kind: string; score: number; total: number; created_at: string }[];
  llm_enabled: boolean;
  saved_count: number;
}

export type Grounding = "notes" | "partial" | "supplementary" | "none";
export type Generator = "llm" | "extractive";
export interface SourceRef {
  doc_id: number;
  doc_name: string;
  page: number | null;
  scope: string;
}

export type LessonLevel = "standard" | "simple" | "beginner" | "detailed" | "exam" | "examples";
export const LESSON_LEVELS: { value: LessonLevel; label: string }[] = [
  { value: "standard", label: "Standard" },
  { value: "simple", label: "Simple" },
  { value: "beginner", label: "Beginner" },
  { value: "detailed", label: "Detailed" },
  { value: "exam", label: "Exam-oriented" },
  { value: "examples", label: "Examples" },
];

export interface LessonSection {
  key: string;
  title: string;
  kind: "text" | "list" | "steps";
  body?: string;
  items?: string[];
  origin: "notes" | "supplementary" | "syllabus";
  note?: string;
}
export interface Lesson {
  level: LessonLevel;
  level_label: string;
  generator: Generator;
  grounding: Grounding;
  objectives: string[];
  est_minutes: number;
  subtopics: string[];
  sections: LessonSection[];
  sources: SourceRef[];
  notice: string | null;
  material_chunks: number;
  cached: boolean;
  generated_at: string;
}

export type ResourceKind = "summary" | "key_concepts" | "flashcards" | "mcq" | "short_answer" | "revision_notes";
interface ResourceBase {
  generator: Generator;
  grounding: Grounding;
  empty: boolean;
  notice: string | null;
  sources?: SourceRef[];
  cached?: boolean;
  generated_at?: string;
}
export interface SummaryResource extends ResourceBase { summary: string; key_points: string[] }
export interface ConceptsResource extends ResourceBase { concepts: { term: string; explanation: string }[] }
export interface FlashcardsResource extends ResourceBase { cards: { front: string; back: string }[] }
export interface McqResource extends ResourceBase { questions: { question: string; options: string[] }[] }
export interface ShortAnswerResource extends ResourceBase { questions: { question: string; answer: string }[] }
export interface RevisionNotesResource extends ResourceBase { notes: string }
export interface ResourceMap {
  summary: SummaryResource;
  key_concepts: ConceptsResource;
  flashcards: FlashcardsResource;
  mcq: McqResource;
  short_answer: ShortAnswerResource;
  revision_notes: RevisionNotesResource;
}

export interface PracticeResult {
  correct: number;
  total: number;
  score_pct: number;
  results: { question: string; options: string[]; answer_index: number; explanation?: string; selected: number | null; is_correct: boolean }[];
  note: string | null;
  progress: TopicProgress;
}

export interface SavedNote {
  id: number;
  topic_id: number;
  title: string;
  content: string;
  created_at: string;
  topic_title?: string;
  subject_name?: string;
}

export interface StudySession {
  id: number;
  topic_id: number | null;
  subject_id: number | null;
  task_id: number | null;
  kind: "learn" | "revise" | "practice" | "free";
  started_at: string;
  ended_at: string | null;
  duration_sec: number;
  topic_title?: string | null;
  subject_name?: string | null;
}

export type TutorIntent = "ask" | "simplify" | "example" | "steps" | "summary" | "exam" | "questions" | "compare" | "revise";
export interface TutorMessage {
  id: number;
  role: "user" | "assistant";
  intent: TutorIntent;
  content: string;
  sources: SourceRef[];
  grounding: Grounding | "";
  generator: Generator | "";
  created_at: string;
  widened?: boolean;
}
export interface TutorContext {
  topicId?: number;
  unitId?: number;
  subjectId?: number;
}

/* ---- planning ---- */

export interface Preferences {
  user_id: number;
  weekday_minutes: number[]; // Monday..Sunday
  preferred_time: "morning" | "afternoon" | "evening" | "night";
  session_minutes: number;
  max_tasks: number;
  revision_intervals: number[];
  goal: string;
  updated_at: string;
}

export type TaskKind = "learn" | "continue" | "revise" | "clarify" | "practice";
export type TaskStatus = "pending" | "in_progress" | "done" | "skipped";
export interface StudyTask {
  id: number;
  topic_id: number | null;
  subject_id: number | null;
  kind: TaskKind;
  title: string;
  reason: string;
  est_minutes: number;
  status: TaskStatus;
  position: number;
  scheduled_date: string;
  original_date: string | null;
  manual: number;
  completed_at: string | null;
  topic_title?: string;
  unit_id?: number;
  unit_title?: string;
  subject_name?: string;
  topic_status?: TopicStatus;
}
export interface DayPlan {
  date: string;
  budget_minutes: number;
  planned_minutes: number;
  done_minutes: number;
  studied_minutes: number;
  tasks: StudyTask[];
  message: string | null;
  is_past: boolean;
}
export interface WeekDay {
  date: string;
  budget_minutes: number;
  tasks: number;
  done: number;
  minutes: number;
}
export interface Candidate {
  topic_id: number;
  topic_title: string;
  subject_id: number;
  subject_name: string;
  unit_title: string;
  status: TopicStatus;
  kind: TaskKind;
  score: number;
  est_minutes: number;
  reasons: string[];
  exam_days: number | null;
}

export interface RevisionItem {
  topic_id: number;
  title: string;
  subject_id: number;
  subject_name: string;
  unit_title: string;
  status: TopicStatus;
  status_reason: string | null;
  due_date: string | null;
  interval_days: number | null;
  step: number | null;
  review_count: number | null;
  last_reviewed_at: string | null;
  last_rating: string | null;
  reason: string | null;
  why?: string;
}
export interface RevisionOverview {
  due: RevisionItem[];
  upcoming: RevisionItem[];
  recent: RevisionItem[];
  intervals: number[];
}
export type ReviewRating = "again" | "hard" | "good" | "easy";

export interface ProgressTopic {
  id: number;
  title: string;
  status: TopicStatus;
  status_source: string | null;
  status_reason: string | null;
  time_spent_sec: number;
  doubts_asked: number;
  revisions_done: number;
  assessment_correct: number | null;
  assessment_total: number | null;
  last_studied_at: string | null;
  due_date: string | null;
}
export interface ProgressData {
  semester: { id: number; name: string };
  overall: Rollup;
  subjects: {
    id: number;
    name: string;
    code: string;
    color: string;
    progress: Rollup;
    time_spent_min: number;
    units: { id: number; title: string; progress: Rollup; topics: ProgressTopic[] }[];
  }[];
  daily: { date: string; minutes: number; sessions: number; events: number }[];
  history: { kind: string; detail: string; created_at: string; topic_id: number | null; topic_title: string | null; subject_name: string | null }[];
  totals: { study_minutes: number; practice_attempts: number; practice_accuracy: number | null; doubts_asked: number; revisions: number };
}

export interface Dashboard {
  name: string;
  semester: { id: number; name: string; start_date: string | null; end_date: string | null } | null;
  plan?: DayPlan;
  overview?: Rollup;
  subjects?: { id: number; name: string; code: string; color: string; progress: Rollup }[];
  exams?: (Exam & { days_left: number })[];
  revision_due?: number;
  classes_today?: { start_time: string; end_time: string; kind: EntryKind; label: string; room: string; subject_name: string | null; subject_id: number | null; color: string | null }[];
  week_study_minutes?: number;
  continue?: { id: number; title: string; subject_name: string; status: TopicStatus; last_opened_at: string }[];
  priorities?: Candidate[];
}

export interface Health {
  status: string;
  llm_enabled: boolean;
  ocr_enabled: boolean;
  model: string | null;
}

/* ===================================================== tiny helpers ===== */

export const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
export const DAYS_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export const get = async <T,>(url: string, params?: Record<string, unknown>) => (await api.get<T>(url, { params })).data;
export const post = async <T,>(url: string, body?: unknown, params?: Record<string, unknown>) =>
  (await api.post<T>(url, body, { params })).data;
export const patch = async <T,>(url: string, body?: unknown, params?: Record<string, unknown>) =>
  (await api.patch<T>(url, body, { params })).data;
export const put = async <T,>(url: string, body?: unknown, params?: Record<string, unknown>) =>
  (await api.put<T>(url, body, { params })).data;
export const del = async <T,>(url: string, params?: Record<string, unknown>) => (await api.delete<T>(url, { params })).data;
