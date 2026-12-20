"use client";

import { useSyncExternalStore } from "react";

import type { Session } from "@/lib/types";

const KEY = "itops19.session";
const CHANGE_EVENT = "itops19:session";

// Cache the parsed value so useSyncExternalStore sees a stable snapshot.
let cachedRaw: string | null = null;
let cachedSession: Session | null = null;

export function readSession(): Session | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(KEY);
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    cachedSession = raw ? (JSON.parse(raw) as Session) : null;
  }
  return cachedSession;
}

export function saveSession(session: Session | null) {
  if (session) window.localStorage.setItem(KEY, JSON.stringify(session));
  else window.localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

function subscribe(onChange: () => void) {
  window.addEventListener(CHANGE_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(CHANGE_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

/** The demo session. Always null on the server and during hydration, then the stored value. */
export function useSession(): Session | null {
  return useSyncExternalStore(subscribe, readSession, () => null);
}
