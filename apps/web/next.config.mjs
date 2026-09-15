import nextEnv from "@next/env";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// Root .env is shared with Compose; values remain server-only.
nextEnv.loadEnvConfig(
  resolve(dirname(fileURLToPath(import.meta.url)), "../.."),
);

const nextConfig = {
  poweredByHeader: false,
  distDir: process.env.NEXT_BUILD_DIR || ".next",
};
export default nextConfig;
