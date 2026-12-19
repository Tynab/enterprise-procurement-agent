import { describe, expect, it } from "vitest";
import { money, statusLabel } from "./format";

describe("format helpers", () => {
  it("formats VND without decimals", () => {
    expect(money(190_000_000).replace(/\s/g, " ")).toMatch(/^190\.000\.000 ₫$/);
  });

  it("labels known statuses and passes unknown ones through", () => {
    expect(statusLabel("pending_approval")).toBe("Pending approval");
    expect(statusLabel("something_new")).toBe("something_new");
  });
});
