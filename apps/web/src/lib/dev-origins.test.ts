import { describe, expect, it } from "vitest";
// The exact matcher `next dev` uses to block cross-origin /_next and HMR requests.
import { isCsrfOriginAllowed } from "next/dist/server/app-render/csrf-protection";

import { devOrigins } from "./dev-origins";

// Next 16 always allows localhost; everything else must be listed, or the page
// renders server-side but its scripts and HMR socket are refused (403) and it
// never hydrates.
const allowed = (optIn?: string) => ["localhost", "**.localhost", ...devOrigins(optIn)];

describe("allowedDevOrigins", () => {
  it("defaults to this machine only", () => {
    expect(isCsrfOriginAllowed("127.0.0.1", allowed())).toBe(true);
    for (const host of ["192.168.1.20", "10.0.0.5", "172.20.3.4", "evil.example.com"]) {
      expect(isCsrfOriginAllowed(host, allowed())).toBe(false);
      expect(isCsrfOriginAllowed(host, allowed("0"))).toBe(false);
    }
  });

  it.each(["127.0.0.1", "192.168.1.20", "10.0.0.5", "172.20.3.4"])(
    "with DEV_ALLOW_PRIVATE_NETWORK=1 lets the page hydrate at %s",
    (host) => {
      expect(isCsrfOriginAllowed(host, allowed("1"))).toBe(true);
    },
  );

  it("never allows public hosts, even when opted in", () => {
    expect(isCsrfOriginAllowed("evil.example.com", allowed("1"))).toBe(false);
    expect(isCsrfOriginAllowed("8.8.8.8", allowed("1"))).toBe(false);
  });
});
