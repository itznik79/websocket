import { currentUser } from "@clerk/nextjs/server";

/**
 * Protected placeholder (proxy.ts requires a signed-in user for /chat). This proves the auth flow
 * end-to-end; the real premium chat UI replaces this in Phase 6.
 */
export default async function ChatPage() {
  const user = await currentUser();
  const name = user?.firstName ?? user?.username ?? "there";

  return (
    <main className="mx-auto flex min-h-[calc(100dvh-57px)] max-w-3xl flex-col justify-center gap-4 px-6 py-16">
      <h1 className="text-3xl font-semibold text-white">Welcome, {name} 👋</h1>
      <p className="text-gray-400">
        You&apos;re authenticated — this page is protected by Clerk. The real chat interface
        (channels, DMs, realtime messaging) lands in <strong>Phase&nbsp;6</strong>.
      </p>
      <p className="text-sm text-gray-500">
        Signed in as Clerk user <code className="text-gray-400">{user?.id}</code>
      </p>
    </main>
  );
}
