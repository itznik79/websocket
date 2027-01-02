import Link from "next/link";
import { auth } from "@clerk/nextjs/server";
import { UserButton } from "@clerk/nextjs";

/**
 * Top bar. Server component: it reads the session with `auth()` and renders the signed-in avatar
 * menu (`<UserButton>`) or a sign-in link accordingly. This avoids relying on the newer
 * <Show> control component and keeps the auth check on the server.
 */
export default async function Header() {
  const { userId } = await auth();

  return (
    <header className="sticky top-0 z-10 border-b border-[--color-border] bg-[--color-bg]/70 backdrop-blur">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold text-white">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[--color-accent] to-[--color-accent-soft] text-sm">
            ◆
          </span>
          Realtime Chat
        </Link>

        <nav className="flex items-center gap-4 text-sm">
          {userId ? (
            <>
              <Link href="/chat" className="text-gray-300 hover:text-white">
                Chat
              </Link>
              <UserButton />
            </>
          ) : (
            <>
              <Link href="/sign-in" className="text-gray-300 hover:text-white">
                Sign in
              </Link>
              <Link
                href="/sign-up"
                className="rounded-lg bg-[--color-accent] px-3 py-1.5 font-medium text-white hover:opacity-90"
              >
                Sign up
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
