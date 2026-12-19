import { describe, expect, it } from "vitest";
import { safeNext } from "./navigation";

const origin = "https://procurement.acme.vn";

describe("safeNext", () => {
  it("keeps paths on this site", () => {
    expect(safeNext("/requests?id=4", origin)).toBe("/requests?id=4");
    expect(safeNext("/agent#top", origin)).toBe("/agent#top");
  });

  it("refuses anything that leaves the site", () => {
    for (const value of ["//evil.example", "/\\evil.example", "/\t/evil.example", "https://evil.example", "javascript:alert(1)"]) {
      expect(safeNext(value, origin)).toBe("/");
    }
  });

  it("falls back to the dashboard when empty", () => {
    expect(safeNext(null, origin)).toBe("/");
    expect(safeNext("", origin)).toBe("/");
  });
});
