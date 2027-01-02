import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import Header from "./Header";
import "./globals.css";

export const metadata: Metadata = {
  title: "Realtime Chat",
  description: "Production-scalable real-time chat — channels + DMs.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  // Core 3: ClerkProvider must live INSIDE <body>, not wrap <html>.
  return (
    <html lang="en">
      <body>
        <ClerkProvider>
          <Header />
          {children}
        </ClerkProvider>
      </body>
    </html>
  );
}
