"use client";
import { useEffect, useState, useSyncExternalStore } from "react";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code: string,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    ...options,
    cache: "no-store",
    credentials: "same-origin",
    headers: {
      "X-Admin-Request": "1",
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });
  const method = (options.method ?? "GET").toUpperCase();
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    // A signed-in request whose session ended: back to the login page. Not for auth/*:
    // the start-up session check, login and the forgot/reset password pages work signed
    // out (the workspace shell sends signed-out visitors to /login itself).
    if (response.status === 401 && !path.startsWith("auth/"))
      window.dispatchEvent(new Event("admin:unauthorized"));
    const detail = Array.isArray(error.detail)
      ? error.detail.map((item: { msg?: string }) => item.msg).join(". ")
      : "";
    throw new ApiError(
      response.status,
      error.message || detail || "The request could not be completed.",
      error.code || "request_failed",
    );
  }
  const result =
    response.status === 204 ? (undefined as T) : ((await response.json()) as T);
  if (method !== "GET") {
    // Signing in or out starts over; any other change may affect what pages show.
    if (path.startsWith("auth/")) clearCache();
    else invalidateAll();
  }
  return result;
}
export function query(
  values: Record<string, string | number | boolean | null | undefined>,
) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== "" && value !== null && value !== undefined)
      params.set(key, String(value));
  });
  return params.toString();
}
// --- Query cache ---------------------------------------------------------------------------
// Pages show the data they had last time at once and refresh it in the background
// (stale-while-revalidate). Browser memory only: never written to storage, because it holds
// stock and prices. Cleared on sign-in, sign-out and an ended session.

type Entry = {
  data?: unknown;
  error?: string;
  fetchedAt: number; // 0: stale
  loading?: Promise<void>;
};
const FRESH_MS = 10_000; // a fetch this recent (e.g. a prefetch) is not repeated on mount
const MAX_ENTRIES = 150; // every search term is a key; the oldest go first
const cache = new Map<string, Entry>();
const watched = new Map<string, number>(); // paths shown on screen now
const listeners = new Set<() => void>();
let generation = 0; // responses from before clearCache() are dropped

function emit() {
  listeners.forEach((listener) => listener());
}
function setEntry(path: string, entry: Entry) {
  cache.delete(path); // re-insert: the Map keeps the most recently used last
  cache.set(path, entry);
  while (cache.size > MAX_ENTRIES) {
    const oldest = [...cache.keys()].find((key) => !watched.has(key));
    if (oldest === undefined) break;
    cache.delete(oldest);
  }
  emit();
}
function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Fetches `path` into the cache unless it was fetched in the last few seconds (or `force`).
 * One request per path at a time; it is never aborted, so a prefetch is not wasted. */
export function load(path: string, force = false): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  const entry = cache.get(path);
  if (entry?.loading) return entry.loading;
  if (
    !force &&
    entry?.data !== undefined &&
    Date.now() - entry.fetchedAt < FRESH_MS
  )
    return Promise.resolve();
  const started = generation;
  const loading = api<unknown>(path)
    .then((data) => {
      if (started === generation)
        setEntry(path, { data, fetchedAt: Date.now() });
    })
    .catch((error: Error) => {
      if (started !== generation) return;
      const previous = cache.get(path);
      // With data on screen, a failed refresh keeps it; the error shows only without data.
      setEntry(path, {
        data: previous?.data,
        error: previous?.data === undefined ? error.message : undefined,
        fetchedAt: previous?.data === undefined ? 0 : previous.fetchedAt,
      });
    });
  setEntry(path, {
    ...entry,
    error: entry?.data === undefined ? undefined : entry.error,
    fetchedAt: entry?.fetchedAt ?? 0,
    loading,
  });
  return loading;
}
/** Warm the cache for a page the admin is likely to open next. */
export function prefetch(path: string) {
  void load(path);
}
/** After a change: everything is stale; what is on screen refreshes now. */
export function invalidateAll() {
  for (const [path, entry] of cache) {
    if (watched.has(path)) void load(path, true);
    else cache.set(path, { ...entry, fetchedAt: 0 });
  }
}
export function clearCache() {
  generation++;
  cache.clear();
  emit();
}
if (typeof window !== "undefined")
  window.addEventListener("admin:unauthorized", clearCache);

type Row = Record<string, unknown>;
function patchValue(value: unknown, id: string, patch: Row): unknown {
  if (Array.isArray(value))
    return value.map((item) => patchValue(item, id, patch));
  if (!value || typeof value !== "object") return value;
  const record = value as Row;
  let next: Row = record.id === id ? { ...record, ...patch } : record;
  for (const [key, child] of Object.entries(record))
    if (Array.isArray(child)) {
      const patched = patchValue(child, id, patch);
      if (patched !== child) next = { ...next, [key]: patched };
    }
  return next;
}
/** Applies `patch` to the record with this id wherever it appears in the cache (lists,
 * details, nested options). Returns the previous entries for rollback. */
function patchRecord(id: string, patch: Row): Map<string, Entry> {
  const before = new Map<string, Entry>();
  for (const [path, entry] of cache) {
    if (entry.data === undefined) continue;
    const data = patchValue(entry.data, id, patch);
    if (JSON.stringify(data) !== JSON.stringify(entry.data)) {
      before.set(path, entry);
      cache.set(path, { ...entry, data });
    }
  }
  emit();
  return before;
}
const latest = new Map<string, number>(); // per record: the newest optimistic change
/** Shows `patch` on screen at once, then sends `request`. On success the server's record
 * replaces the guess; on failure the previous values come back and the error is thrown.
 * An older response never overwrites a newer change to the same record. */
export async function optimistic<T>(
  id: string,
  patch: Row,
  request: () => Promise<T>,
): Promise<T> {
  const sequence = (latest.get(id) ?? 0) + 1;
  latest.set(id, sequence);
  const before = patchRecord(id, patch);
  try {
    const result = await request();
    if (latest.get(id) === sequence && result && typeof result === "object")
      patchRecord(id, result as Row);
    return result;
  } catch (error) {
    if (latest.get(id) === sequence) {
      for (const [path, entry] of before)
        if (cache.has(path)) cache.set(path, entry);
      emit();
    }
    throw error;
  }
}

export function useQuery<T>(path: string | null) {
  const entry = useSyncExternalStore(
    subscribe,
    () => (path ? cache.get(path) : undefined),
    () => undefined, // nothing is cached while rendering on the server
  );
  useEffect(() => {
    if (!path) return;
    watched.set(path, (watched.get(path) ?? 0) + 1);
    void load(path);
    return () => {
      const count = (watched.get(path) ?? 1) - 1;
      if (count > 0) watched.set(path, count);
      else watched.delete(path);
    };
  }, [path]);
  return {
    data: entry?.data as T | undefined,
    error: entry?.error,
    loading: !!path && entry?.data === undefined && !entry?.error,
    refreshing: !!entry?.loading,
    reload: () => {
      if (path) void load(path, true);
    },
  };
}
export function useDebounced(value: string, delay = 300) {
  const [result, setResult] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setResult(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return result;
}
export function date(value?: string | null) {
  return value
    ? new Intl.DateTimeFormat("en-PK", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date(value))
    : "—";
}
export function number(value?: number) {
  return value === undefined ? "—" : value.toLocaleString("en-PK");
}
/** Admin-only selling price (Rs); customers never see it. */
export function price(value?: number | null) {
  return value === undefined || value === null
    ? "—"
    : `Rs ${value.toLocaleString("en-PK", { maximumFractionDigits: 2 })}`;
}
export function label(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/^\w/, (char) => char.toUpperCase());
}

export function downloadCsv(
  filename: string,
  rows: (string | number | null | undefined)[][],
) {
  const csv = rows
    .map((row) =>
      row
        .map((value) => {
          let text = String(value ?? "");
          if (/^[\s]*[=+\-@\t\r]/.test(text)) text = `'${text}`;
          return `"${text.replaceAll('"', '""')}"`;
        })
        .join(","),
    )
    .join("\r\n");
  const url = URL.createObjectURL(
    new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
