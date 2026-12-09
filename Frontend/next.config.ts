import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  experimental: {
    // Document uploads go through a Server Action (backend limit: 25 MB per file + form overhead).
    serverActions: { bodySizeLimit: "26mb" },
    // proxy.ts buffers request bodies; keep the full upload intact for the action behind it.
    proxyClientMaxBodySize: "26mb",
  },
  async redirects() {
    // Only the admin area exists for now.
    return [{ source: "/", destination: "/admin", permanent: false }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
