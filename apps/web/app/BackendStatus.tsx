"use client";

import { useEffect, useState } from "react";

type Status = "checking" | "online" | "offline";

const BACKEND_URL =
  process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

/**
 * Small live indicator that pings the FastAPI backend's /healthz endpoint.
 * Phase 1 proof that the frontend can reach the backend via env-driven config.
 */
export default function BackendStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let cancelled = false;

    async function ping() {
      try {
        const res = await fetch(`${BACKEND_URL}/healthz`, { cache: "no-store" });
        const ok = res.ok && (await res.json())?.status === "ok";
        if (!cancelled) setStatus(ok ? "online" : "offline");
      } catch {
        if (!cancelled) setStatus("offline");
      }
    }

    ping();
    const id = setInterval(ping, 5000);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  const dot =
    status === "online"
      ? "bg-emerald-400"
      : status === "offline"
        ? "bg-rose-400"
        : "bg-amber-400";

  const label =
    status === "online"
      ? "Backend online"
      : status === "offline"
        ? "Backend offline"
        : "Checking backend…";

  return (
    <div className="inline-flex items-center gap-2 rounded-full border border-[--color-border] bg-[--color-surface]/60 px-3 py-1.5 text-sm text-gray-300 backdrop-blur">
      <span className={`h-2 w-2 rounded-full ${dot} ${status === "checking" ? "animate-pulse" : ""}`} />
      {label}
    </div>
  );
}
