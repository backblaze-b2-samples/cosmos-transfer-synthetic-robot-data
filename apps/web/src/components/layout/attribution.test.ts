import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// The NVIDIA Open Model License asks products built on Cosmos models to say
// "Built on NVIDIA Cosmos". It must stay visible in the UI and in the docs
// that ship with the code.
const ATTRIBUTION = "Built on NVIDIA Cosmos";
const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");

describe("NVIDIA Cosmos attribution", () => {
  it("is in the sidebar footer next to the Backblaze B2 credit", () => {
    const sidebar = read("./app-sidebar.tsx");
    const footer = sidebar.slice(sidebar.indexOf("<SidebarFooter"), sidebar.indexOf("</SidebarFooter>"));
    expect(footer).toContain("Built on Backblaze B2");
    expect(footer).toContain(ATTRIBUTION);
  });

  it("is in the README header area and the third-party notices", () => {
    const readme = read("../../../../../README.md");
    const header = readme.slice(0, readme.indexOf("## Results"));
    expect(header).toContain(ATTRIBUTION);
    expect(read("../../../../../THIRD_PARTY_NOTICES.md")).toContain(ATTRIBUTION);
  });
});
