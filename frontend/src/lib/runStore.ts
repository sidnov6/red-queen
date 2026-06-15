"use client";

import { useEffect, useState } from "react";

const KEY = "redqueen.currentRun";
const EVT = "redqueen:run-changed";

export function setCurrentRun(id: string | null) {
  if (typeof window === "undefined") return;
  if (id) localStorage.setItem(KEY, id);
  else localStorage.removeItem(KEY);
  window.dispatchEvent(new CustomEvent(EVT, { detail: id }));
}

/** Shared "current run id" across pages, backed by localStorage + a window event. */
export function useCurrentRun(): [string | null, (id: string | null) => void] {
  const [id, setId] = useState<string | null>(null);

  useEffect(() => {
    setId(localStorage.getItem(KEY));
    const onChange = (e: Event) => setId((e as CustomEvent).detail ?? localStorage.getItem(KEY));
    const onStorage = () => setId(localStorage.getItem(KEY));
    window.addEventListener(EVT, onChange);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(EVT, onChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return [id, setCurrentRun];
}
