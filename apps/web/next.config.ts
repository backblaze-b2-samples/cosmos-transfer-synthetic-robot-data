import type { NextConfig } from "next";

import { devOrigins } from "./src/lib/dev-origins";

// Allow `next/image` to optimize remote previews coming from Backblaze B2.
// Presigned download URLs use the bucket-specific S3 hostname pattern:
//   <bucket>.s3.<region>.backblazeb2.com    (path-style and virtual-host)
//   s3.<region>.backblazeb2.com             (path-style)
// One wildcard covers every region + bucket, so this config drops in
// without per-deployment tweaks.
//
// allowedDevOrigins: `next dev` only serves /_next scripts and the HMR socket
// to localhost by default, so a page opened at 127.0.0.1 rendered but never
// hydrated. Private-network hosts are added only with the explicit
// DEV_ALLOW_PRIVATE_NETWORK=1 opt-in (see src/lib/dev-origins.ts), the same
// switch scripts/dev-network.mjs uses for the API's dev CORS and the bind host.
const nextConfig: NextConfig = {
  allowedDevOrigins: devOrigins(process.env.DEV_ALLOW_PRIVATE_NETWORK),
  transpilePackages: ["@cosmos-transfer-synthetic-robot-data/shared"],
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "**.backblazeb2.com",
      },
    ],
  },
};

export default nextConfig;
