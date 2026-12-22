// Quiet refresh retry, offline status wording and visibility/online triggers.
// Passing refresh errors retry silently (3 tries: 2 s, 5 s, 15 s; again on
// visibilitychange and online). Only shows "Offline. Forecast from <time>."
// when the shown forecast is over 3 hours old and still failing.

import { formatAlertTime } from "./format.js";

export const RETRY_DELAYS_MS = Object.freeze([2_000, 5_000, 15_000]);
export const OFFLINE_AGE_MS = 3 * 3600_000;

export function abortableSleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new DOMException("Aborted", "AbortError"));
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal.reason ?? new DOMException("Aborted", "AbortError"));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener?.("abort", onAbort);
      resolve();
    }, ms);
    timer?.unref?.();
    signal?.addEventListener?.("abort", onAbort, { once: true });
  });
}

export async function retryQuietly(
  task,
  { delays = RETRY_DELAYS_MS, sleep = abortableSleep, signal, onAttemptError } = {}
) {
  let lastError;
  for (let attempt = 0; attempt <= delays.length; attempt++) {
    if (signal?.aborted) {
      throw signal.reason ?? new DOMException("Aborted", "AbortError");
    }
    try {
      return await task(attempt);
    } catch (err) {
      if (signal?.aborted || err?.name === "AbortError" || err?.noRetry) {
        throw err;
      }
      lastError = err;
      onAttemptError?.(err, attempt);
      if (attempt < delays.length) {
        await sleep(delays[attempt], signal);
      }
    }
  }
  throw lastError;
}

export function offlineStatusLine(forecast, now, failing, timeZone) {
  if (!failing || !forecast) return null;
  const updatedAt = forecast.freshDataAt ?? forecast.issuedAt;
  if (!(updatedAt instanceof Date) || !Number.isFinite(updatedAt.getTime())) return null;
  const ageMs = now.getTime() - updatedAt.getTime();
  if (ageMs <= OFFLINE_AGE_MS) return null;
  const tz = timeZone || forecast.place?.timeZone || "UTC";
  return `Offline. Forecast from ${formatAlertTime(updatedAt, now, tz)}.`;
}

export function formatLastError(err) {
  if (!err) return "Network error";
  const raw = typeof err === "string" ? err : err.message || String(err);
  const cleaned = raw.replace(/\s+/g, " ").trim();
  return cleaned || "Network error";
}

export function createRefreshTriggers({ onTrigger, doc = globalThis.document, win = globalThis.window } = {}) {
  const onVisibility = () => {
    if (doc?.visibilityState === "visible") onTrigger?.("visibilitychange");
  };
  const onOnline = () => {
    onTrigger?.("online");
  };
  doc?.addEventListener?.("visibilitychange", onVisibility);
  win?.addEventListener?.("online", onOnline);
  return () => {
    doc?.removeEventListener?.("visibilitychange", onVisibility);
    win?.removeEventListener?.("online", onOnline);
  };
}
