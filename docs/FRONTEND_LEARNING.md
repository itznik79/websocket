# Frontend Learning Notes

> Populated starting Phase 6.

Planned topics: Next.js App Router (server vs client components), Tailwind v4 setup, Clerk integration,
the `useSocket` hook & connection lifecycle, optimistic UI with `clientMsgId`, rendering message lists
efficiently, infinite-scroll history, presence/typing UI, and connection-status handling.

---

## Phase 1 — Next.js skeleton (App Router + Tailwind v4 + env-driven backend ping)

**What we implemented.** `apps/web` with Next.js 16 App Router: `app/layout.tsx` (root layout +
metadata), `app/page.tsx` (server component landing page), `app/BackendStatus.tsx` (client component
that polls the backend `/healthz`), `app/globals.css` (Tailwind v4 + dark/glassy theme tokens).

**Why.**
- *Server vs client components*: the page is a **server component** (no JS shipped for static
  content); `BackendStatus` is a `"use client"` component because it uses `useEffect`/`useState` to
  poll over time. This split is the core App Router mental model.
- *Env-driven config*: the backend URL comes from `NEXT_PUBLIC_BACKEND_URL` (the `NEXT_PUBLIC_` prefix
  is what exposes a var to the browser) — no hardcoded hosts.
- *Tailwind v4*: configured via `@tailwindcss/postcss` + a single `@import "tailwindcss"`; theme
  tokens declared in CSS with `@theme` (v4's config-in-CSS approach, no `tailwind.config.js`).

**How it works internally.** `next build` prerenders `/` as static HTML; `BackendStatus` hydrates on
the client and `fetch`es `/healthz` every 5s, flipping a colored status dot. `tsc --noEmit` is the
Phase-1 "lint"/typecheck.

**Decisions / alternatives.** Hand-written skeleton instead of `create-next-app` (keeps it minimal and
on-spec, avoids an interactive template). ESLint deferred; typecheck suffices for a scaffold.

**Run.** `pnpm install` then `pnpm --filter web dev` → http://localhost:3000.

**Interview questions.** Server vs client components — when is each used and why? What does
`NEXT_PUBLIC_` actually do? How does Tailwind v4 differ from v3 config?

---

## Clerk auth (frontend) — pulled forward from Phase 6

**What we implemented.** `@clerk/nextjs` v7 (Core 3): `proxy.ts` (clerkMiddleware + `/chat(.*)`
protection), `<ClerkProvider>` in `app/layout.tsx`, a server-component `Header` with `<UserButton>`,
hosted `app/sign-in` + `app/sign-up` catch-all pages, and a protected `app/chat` placeholder.

**Why / how it works.**
- *`proxy.ts`* is Next.js 16's request-interception file (was `middleware.ts` ≤ Next 15).
  `clerkMiddleware()` attaches auth to every request; `createRouteMatcher(["/chat(.*)"])` +
  `auth.protect()` redirect anonymous users away from `/chat`. The `matcher` export limits which
  paths the proxy runs on (skips static assets, always runs on APIs).
- *Signed-in vs signed-out UI* is decided on the **server** via `auth()` (`{ userId }`) in `Header`,
  rather than the client control components — one round of truth, no flicker.
- *Hosted `<SignIn>`/`<SignUp>`* are drop-in, fully-featured auth UIs; catch-all routes
  (`[[...sign-in]]`) let Clerk own its multi-step sub-paths (verification, factor-two, etc.).
- *Env vars*: `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` (browser) + `CLERK_SECRET_KEY` (server) +
  sign-in/up URL and fallback-redirect vars.

**Core 3 gotchas (March 2026) we accounted for.**
- `<ClerkProvider>` goes **inside `<body>`**, not wrapping `<html>`.
- `SignedIn`/`SignedOut`/`Protect` were replaced by `<Show>`; we avoided that entirely by checking
  `auth()` server-side.
- Redirect props renamed (`afterSignInUrl` → `fallbackRedirectUrl`); min Next 16.0.10, Node 20.9+.

**Run / verify (needs real keys).**
```bash
cp apps/web/.env.example apps/web/.env.local   # paste real pk_test_ / sk_test_
pnpm --filter web dev                           # visit / → Sign up → lands on /chat
```
Without a valid publishable key Clerk throws at render — so a full build/dev run is the verification
step performed once keys are present. `tsc --noEmit` passes without keys.

**Interview questions.** Why check auth in middleware/proxy vs in the page? What does a catch-all
route buy an auth provider? Publishable vs secret key — what's safe in the browser and why?
