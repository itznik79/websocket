import Link from "next/link";
import BackendStatus from "./BackendStatus";

const PHASES = [
  { n: 1, label: "Project setup", state: "current" },
  { n: 2, label: "DB & backend foundation", state: "todo" },
  { n: 3, label: "Auth & REST APIs", state: "todo" },
  { n: 4, label: "WebSocket foundation", state: "todo" },
  { n: 5, label: "Core realtime messaging", state: "todo" },
  { n: 6, label: "Frontend integration", state: "todo" },
] as const;

export default function Home() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-3xl flex-col justify-center gap-10 px-6 py-16">
      <div className="flex flex-col gap-5">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-[--color-accent] to-[--color-accent-soft] text-lg font-bold text-white shadow-lg shadow-indigo-500/20">
            ◆
          </div>
          <BackendStatus />
        </div>

        <h1 className="text-balance text-4xl font-semibold tracking-tight text-white sm:text-5xl">
          Realtime Chat
        </h1>
        <p className="max-w-xl text-pretty text-lg leading-relaxed text-gray-400">
          A production-scalable chat platform — public/private channels and 1:1 DMs, built to scale
          toward 100k+ concurrent connections. This is the Phase&nbsp;1 scaffold; the chat interface
          arrives in Phase&nbsp;6.
        </p>

        <div>
          <Link
            href="/chat"
            className="inline-flex items-center gap-2 rounded-xl bg-[--color-accent] px-5 py-2.5 font-medium text-white shadow-lg shadow-indigo-500/20 transition hover:opacity-90"
          >
            Open chat →
          </Link>
          <p className="mt-2 text-sm text-gray-500">Requires sign-in (protected by Clerk).</p>
        </div>
      </div>

      <div className="rounded-2xl border border-[--color-border] bg-[--color-surface]/50 p-6 backdrop-blur">
        <h2 className="mb-4 text-sm font-medium uppercase tracking-wider text-gray-500">
          Build progress
        </h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {PHASES.map((p) => (
            <li
              key={p.n}
              className="flex items-center gap-3 rounded-xl border border-transparent px-3 py-2 text-sm"
            >
              <span
                className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
                  p.state === "current"
                    ? "bg-[--color-accent] text-white"
                    : "bg-white/5 text-gray-500"
                }`}
              >
                {p.n}
              </span>
              <span className={p.state === "current" ? "text-gray-200" : "text-gray-500"}>
                {p.label}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
