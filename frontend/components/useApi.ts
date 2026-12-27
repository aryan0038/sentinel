"use client";
import { useEffect, useState } from "react";
import { getJSON } from "@/lib/api";

export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    getJSON<T>(path).then((d) => alive && setData(d)).catch(() => alive && setError("Cannot reach the SENTINEL API. Start the backend: uvicorn backend.main:app --port 8000"));
    return () => { alive = false; };
  }, [path]);
  return { data, error };
}
