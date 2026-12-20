import { describe, expect, it } from "vitest";
import { passwordStrength } from "./passwordStrength";

describe("passwordStrength", () => {
  it("scores an empty field as 0 and anything typed as at least 1", () => {
    expect(passwordStrength("").score).toBe(0);
    expect(passwordStrength("a").score).toBe(1);
  });

  it("is weak below the 12 character minimum, and says so", () => {
    const s = passwordStrength("Aa1!Aa1!Aa1");
    expect(s.longEnough).toBe(false);
    expect(s.score).toBe(1);
    expect(s.tips).toContain("longer");
  });

  it("marks repeats, common words and personal details as weak", () => {
    expect(passwordStrength("aaaaaaaaaaaaaaaa").tips).toContain("repeats");
    expect(passwordStrength("password1234567").tips).toContain("common");
    const personal = passwordStrength("alihassan-Zq7#vL", ["alihassan"]);
    expect(personal.tips).toContain("personal");
    expect(personal.score).toBe(1);
  });

  it("rates a long mixed password strong and a long passphrase good or better", () => {
    expect(passwordStrength("Kh7#vQ2!mZp9wL4$xN").score).toBe(4);
    expect(passwordStrength("correct horse battery staple").score).toBeGreaterThanOrEqual(3);
  });
});
