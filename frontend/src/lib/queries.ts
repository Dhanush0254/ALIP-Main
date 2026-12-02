/** React Query keys, in one place so mutations can invalidate the right screens. */
export const keys = {
  me: ["me"] as const,
  health: ["health"] as const,
  setup: ["setup"] as const,
  dashboard: ["dashboard"] as const,
  semesters: ["semesters"] as const,
  currentSemester: ["semester", "current"] as const,
  semester: (id: number) => ["semester", id] as const,
  subjects: (semesterId: number) => ["subjects", semesterId] as const,
  subject: (id: number) => ["subject", id] as const,
  unit: (id: number) => ["unit", id] as const,
  topic: (id: number) => ["topic", id] as const,
  lesson: (id: number, level: string) => ["lesson", id, level] as const,
  resource: (id: number, kind: string) => ["resource", id, kind] as const,
  saved: (topicId: number) => ["saved", topicId] as const,
  allSaved: ["saved", "all"] as const,
  materials: (scope: Record<string, unknown>) => ["materials", scope] as const,
  material: (id: number) => ["material", id] as const,
  tutor: (ctx: Record<string, unknown>) => ["tutor", ctx] as const,
  preferences: ["preferences"] as const,
  plan: (date: string) => ["plan", date] as const,
  week: (start: string) => ["week", start] as const,
  suggestions: ["suggestions"] as const,
  revision: ["revision"] as const,
  progress: ["progress"] as const,
  sessions: ["sessions"] as const,
};

/**
 * Query-key prefixes that depend on learning state. After a status change, review, task update or upload,
 * invalidate these so every screen shows the same truth.
 */
export const LEARNING_STATE_PREFIXES = [
  ["dashboard"],
  ["plan"],
  ["week"],
  ["suggestions"],
  ["revision"],
  ["progress"],
  ["subject"],
  ["subjects"],
  ["unit"],
  ["topic"],
  ["semester"],
  ["setup"],
] as const;
