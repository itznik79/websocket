import { SignIn } from "@clerk/nextjs";

// Catch-all route so Clerk can handle its multi-step sign-in sub-paths.
export default function SignInPage() {
  return (
    <main className="flex min-h-[calc(100dvh-57px)] items-center justify-center px-6 py-12">
      <SignIn />
    </main>
  );
}
