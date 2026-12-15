import { describe, expect, it } from "vitest";
// The exact matcher `next dev` uses to block cross-origin /_next and HMR requests.
import { isCsrfOriginAllowed } from "next/dist/server/app-render/csrf-protection";

import nextConfig from "../../next.config";

// Next 16 always allows localhost; everything else must be listed, or the page
// renders server-side but its scripts and HMR socket are refused (403) and it
// never hydrates.
const allowed = ["localhost", "**.localhost", ...(nextConfig.allowedDevOrigins ?? [])];

describe("allowedDevOrigins", () => {
  it.each(["127.0.0.1", "192.168.1.20", "10.0.0.5", "172.20.3.4"])(
    "lets the dev page hydrate when opened at %s (loopback or the Network URL)",
    (host) => {
      expect(isCsrfOriginAllowed(host, allowed)).toBe(true);
    },
  );

  it("still refuses public hosts", () => {
    expect(isCsrfOriginAllowed("evil.example.com", allowed)).toBe(false);
    expect(isCsrfOriginAllowed("8.8.8.8", allowed)).toBe(false);
  });
});
