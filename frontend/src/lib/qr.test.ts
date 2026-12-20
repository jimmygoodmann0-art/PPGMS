import { describe, expect, it } from "vitest";
import { encodeQr, qrPath } from "./qr";

describe("encodeQr", () => {
  it("picks the smallest version that fits the text", () => {
    expect(encodeQr("A").size).toBe(21); // version 1
    expect(encodeQr("x".repeat(14)).size).toBe(21);
    expect(encodeQr("x".repeat(15)).size).toBe(25); // version 2
    expect(encodeQr("x".repeat(213)).size).toBe(57); // version 10, the largest supported
  });

  it("refuses text that does not fit", () => {
    expect(() => encodeQr("x".repeat(214))).toThrow();
  });

  it("draws the three finder patterns", () => {
    const m = encodeQr("otpauth://totp/Duuje:ali?secret=JBSWY3DPEHPK3PXP&issuer=Duuje");
    const corners: [number, number][] = [[0, 0], [m.size - 7, 0], [0, m.size - 7]];
    for (const [x0, y0] of corners) {
      for (let i = 0; i < 7; i++) {
        expect(m.dark(x0 + i, y0)).toBe(true); // outer ring
        expect(m.dark(x0, y0 + i)).toBe(true);
        expect(m.dark(x0 + 6, y0 + i)).toBe(true);
        expect(m.dark(x0 + i, y0 + 6)).toBe(true);
      }
      expect(m.dark(x0 + 1, y0 + 1)).toBe(false); // light ring
      expect(m.dark(x0 + 3, y0 + 3)).toBe(true); // centre
    }
  });

  it("is deterministic", () => {
    expect(qrPath(encodeQr("same text"))).toBe(qrPath(encodeQr("same text")));
    expect(qrPath(encodeQr("same text"))).not.toBe(qrPath(encodeQr("other text")));
  });
});

describe("qrPath", () => {
  it("offsets the drawing by the quiet zone", () => {
    const path = qrPath(encodeQr("A"), 4);
    expect(path.startsWith("M4 4h7v1h-7z")).toBe(true); // the first finder row is 7 modules wide
  });
});
