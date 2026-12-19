"use client";
import { useMemo, useSyncExternalStore } from "react";
import { getToken } from "./session";
import type { User } from "./types";

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  return () => window.removeEventListener("storage", onChange);
}

// The raw string is a stable snapshot; parsing happens in useMemo.
const clientSnapshot = () => (getToken() ? localStorage.getItem("user") : null);
const serverSnapshot = () => undefined;

/** undefined while rendering on the server, null when signed out, otherwise the stored user. */
export function useSessionUser(): User | null | undefined {
  const raw = useSyncExternalStore(subscribe, clientSnapshot, serverSnapshot);
  return useMemo(() => {
    if (raw === undefined) return undefined;
    if (!raw) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  }, [raw]);
}
