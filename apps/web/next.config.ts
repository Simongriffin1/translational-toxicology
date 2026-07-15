import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@hss/config", "@hss/contracts", "@hss/ui"],
};

export default nextConfig;
