import type { NextConfig } from "next";

// For the Hugging Face Docker Space we export a fully static frontend that the
// FastAPI backend serves on the same origin (set NEXT_OUTPUT=export at build).
// Local dev (`npm run dev`) and a normal `npm run build` are unaffected.
const isExport = process.env.NEXT_OUTPUT === "export";

const nextConfig: NextConfig = {
  output: isExport ? "export" : undefined,
  trailingSlash: isExport,
  images: { unoptimized: true },
};

export default nextConfig;
