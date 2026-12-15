import type { NextConfig } from "next";

// Allow `next/image` to optimize remote previews coming from Backblaze B2.
// Presigned download URLs use the bucket-specific S3 hostname pattern:
//   <bucket>.s3.<region>.backblazeb2.com    (path-style and virtual-host)
//   s3.<region>.backblazeb2.com             (path-style)
// One wildcard covers every region + bucket, so this config drops in
// without per-deployment tweaks.
//
// allowedDevOrigins: `next dev` only serves /_next scripts and the HMR socket
// to localhost by default, so a page opened at 127.0.0.1 or at the Network URL
// it prints rendered but never hydrated. Loopback and private-network (RFC 1918)
// hosts are allowed; scripts/dev.sh opens the API's dev CORS to the same set.
const PRIVATE_172 = Array.from({ length: 16 }, (_, i) => `172.${16 + i}.*.*`);

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1", "10.*.*.*", "192.168.*.*", ...PRIVATE_172],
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
