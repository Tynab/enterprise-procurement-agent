import { describe, expect, it } from "vitest";
import { errorMessage } from "./errors";

describe("errorMessage", () => {
  it("uses a string detail as is", () => {
    expect(errorMessage({ response: { status: 409, data: { detail: "Request is not pending approval" } } })).toBe(
      "Request is not pending approval",
    );
  });

  it("joins FastAPI validation issues instead of rendering an object", () => {
    const error = {
      response: {
        status: 422,
        data: { detail: [{ loc: ["body", "email"], msg: "Value error, Enter a valid email address" }, { msg: "Field required" }] },
      },
    };
    expect(errorMessage(error)).toBe("email: Value error, Enter a valid email address; Field required");
  });

  it("explains network failures and timeouts", () => {
    expect(errorMessage({ message: "Network Error" })).toMatch(/Không kết nối/);
    expect(errorMessage({ code: "ECONNABORTED" })).toMatch(/quá lâu/);
  });

  it("covers rate limits, server errors and unknown values", () => {
    expect(errorMessage({ response: { status: 429, data: {} } })).toMatch(/quá nhanh/);
    expect(errorMessage({ response: { status: 500, data: {} } })).toMatch(/sự cố/);
    expect(errorMessage(undefined, "fallback")).toBe("fallback");
  });
});
