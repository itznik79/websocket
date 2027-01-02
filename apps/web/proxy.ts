// Next.js 16 request interception (the file is `proxy.ts`; on Next 15 and earlier it was
// `middleware.ts`). Clerk's middleware attaches auth to every request; we additionally require
// a signed-in user for the chat routes.
//
// We match the protected path directly via `req.nextUrl.pathname` rather than Clerk's
// `createRouteMatcher`, which is deprecated in the current SDK.
import { clerkMiddleware } from "@clerk/nextjs/server";

export default clerkMiddleware(async (auth, req) => {
  if (req.nextUrl.pathname.startsWith("/chat")) {
    await auth.protect(); // redirects unauthenticated users to the sign-in page
  }
});

export const config = {
  matcher: [
    // Skip Next.js internals and static files, but always run on app routes…
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    // …and always run on API routes.
    "/(api|trpc)(.*)",
  ],
};
