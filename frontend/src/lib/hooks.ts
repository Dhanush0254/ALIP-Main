import { useEffect, useRef } from "react";
import type { QueryClient } from "@tanstack/react-query";

import { LEARNING_STATE_PREFIXES } from "@/lib/queries";
import { API_BASE, getAuthToken, post, type StudySession } from "@/lib/api";

/** Refresh every screen that shows learning state (status, plan, revision, progress, dashboards). */
export function invalidateLearning(qc: QueryClient) {
  for (const prefix of LEARNING_STATE_PREFIXES) void qc.invalidateQueries({ queryKey: prefix as unknown as unknown[] });
}

/**
 * Track a real study session while a page is open: starts on mount, counts only seconds while the tab is visible,
 * and ends on unmount (or page hide) reporting the active time. The server caps it by wall-clock time.
 */
export function useStudySession(opts: { topicId?: number; taskId?: number; kind?: StudySession["kind"]; enabled?: boolean }) {
  const { topicId, taskId, kind = "learn", enabled = true } = opts;
  const sessionId = useRef<number | null>(null);
  const active = useRef(0);
  const lastTick = useRef<number | null>(null);

  useEffect(() => {
    if (!enabled || (!topicId && !taskId)) return;
    let cancelled = false;
    active.current = 0;
    lastTick.current = document.visibilityState === "visible" ? Date.now() : null;
    void post<StudySession>("/sessions/start", { topic_id: topicId, task_id: taskId, kind })
      .then((s) => {
        if (cancelled) void post(`/sessions/${s.id}/end`, { active_seconds: 0 });
        else sessionId.current = s.id;
      })
      .catch(() => undefined);

    const tick = () => {
      if (lastTick.current !== null) active.current += (Date.now() - lastTick.current) / 1000;
      lastTick.current = document.visibilityState === "visible" ? Date.now() : null;
    };
    const onVisibility = () => tick();
    const end = () => {
      tick();
      const id = sessionId.current;
      if (id === null) return;
      sessionId.current = null;
      const body = JSON.stringify({ active_seconds: Math.round(active.current) });
      const token = getAuthToken();
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers.Authorization = `Bearer ${token}`;
      // keepalive so the request survives the tab closing
      void fetch(`${API_BASE}/sessions/${id}/end`, {
        method: "POST",
        headers,
        body,
        credentials: "include",
        keepalive: true,
      }).catch(() => undefined);
    };
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", end);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", end);
      end();
    };
  }, [topicId, taskId, kind, enabled]);

  /** Seconds of visible time so far (for a small on-page timer). */
  return () => {
    const extra = lastTick.current !== null ? (Date.now() - lastTick.current) / 1000 : 0;
    return Math.round(active.current + extra);
  };
}

export function formatMinutes(min: number) {
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60);
  const m = min % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

export function daysLabel(days: number) {
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days < 0) return `${-days} day${days === -1 ? "" : "s"} ago`;
  return `in ${days} days`;
}
