/**
 * Hosts `next dev` serves its /_next scripts and HMR socket to, besides
 * localhost (always allowed). Default: 127.0.0.1 only. Private-network
 * (RFC 1918) hosts need the explicit DEV_ALLOW_PRIVATE_NETWORK=1 opt-in, the
 * same switch scripts/dev-network.mjs uses for the API's dev CORS and the web
 * bind address. Public hosts are never allowed.
 */
export function devOrigins(optIn: string | undefined): string[] {
  const open = ["1", "true", "yes"].includes((optIn ?? "").trim().toLowerCase());
  if (!open) return ["127.0.0.1"];
  const private172 = Array.from({ length: 16 }, (_, i) => `172.${16 + i}.*.*`);
  return ["127.0.0.1", "10.*.*.*", "192.168.*.*", ...private172];
}
