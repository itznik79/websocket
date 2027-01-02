import { SignUp } from "@clerk/nextjs";

// Catch-all route so Clerk can handle its multi-step sign-up sub-paths.
export default function SignUpPage() {
  return (
    <main className="flex min-h-[calc(100dvh-57px)] items-center justify-center px-6 py-12">
      <SignUp />
    </main>
  );
}
