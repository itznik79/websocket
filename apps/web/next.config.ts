import { resolve } from "node:path";
import { config as loadEnv } from "dotenv";
import type { NextConfig } from "next";

// Single source of truth: load the monorepo-root .env so the frontend and backend share ONE
// credentials file (no per-app .env). This runs before compilation, so NEXT_PUBLIC_* vars land in
// process.env in time for Next to inline them into the client bundle. Secrets (non NEXT_PUBLIC_)
// stay server-side — Next never ships them to the browser.
loadEnv({ path: resolve(process.cwd(), "../../.env") });

const nextConfig: NextConfig = {
  reactStrictMode: true,
};

export default nextConfig;
