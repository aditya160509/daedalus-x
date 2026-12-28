import path from "node:path";
import type { NextConfig } from "next";

const API_ORIGIN = process.env.DAEDALUS_API_ORIGIN ?? "http://127.0.0.1:8000";

// `next build` writes plain files to out/, which the Python API serves without Node.
const nextConfig: NextConfig = {
  reactStrictMode: true,
  reactCompiler: true,
  // Names the saved answers of this build, so browsers may keep them for good.
  env: { NEXT_PUBLIC_BUILD: process.env.NODE_ENV === "production" ? String(Date.now()) : "dev" },
  outputFileTracingRoot: path.join(__dirname),
  ...(process.env.NODE_ENV === "production"
    ? { output: "export", trailingSlash: true }
    : {
        async rewrites() {
          return [{ source: "/api/:path*", destination: `${API_ORIGIN}/:path*` }];
        },
      }),
};

export default nextConfig;
