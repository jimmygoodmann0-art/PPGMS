/** A quick, honest strength estimate for the password meter. It only guides: the server decides what is accepted (at least 12
 *  characters, not a common password, not all digits, not similar to the username or name). Nothing here leaves the browser. */

export type Strength = { score: 0 | 1 | 2 | 3 | 4; longEnough: boolean; tips: ("longer" | "mix" | "repeats" | "common" | "personal")[] };

export const MIN_LENGTH = 12;
const COMMON = ["password", "passw0rd", "qwerty", "letmein", "welcome", "admin", "iloveyou", "123456", "abc123", "duuje", "puntland", "guard", "somalia"];

export function passwordStrength(password: string, personal: string[] = []): Strength {
  const tips: Strength["tips"] = [];
  const p = password;
  const lower = p.toLowerCase();
  const longEnough = p.length >= MIN_LENGTH;
  if (!p) return { score: 0, longEnough, tips };
  if (!longEnough) tips.push("longer");

  const classes = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((r) => r.test(p)).length;
  const distinct = new Set(p).size;
  const repeats = /(.)\1{2,}/.test(p) || distinct <= Math.max(3, Math.floor(p.length / 3));
  const sequence = /(0123|1234|2345|3456|4567|5678|6789|abcd|bcde|cdef|qwer|wert|erty|asdf|sdfg)/i.test(p);
  const common = COMMON.some((w) => lower.includes(w));
  const personalHit = personal.some((w) => w.length >= 3 && lower.includes(w.toLowerCase()));

  let score = 0;
  score = 1; // anything typed is at least "weak"; 0 is only for an empty field
  if (longEnough) score = 2;
  if (longEnough && classes >= 3 && p.length >= 14) score = 3;
  if (longEnough && classes >= 3 && p.length >= 18) score = 4;
  if (p.length >= 20 && distinct >= 10) score = Math.max(score, 3); // a long passphrase is strong without symbols
  if (p.length >= 28 && distinct >= 12) score = Math.max(score, 4);
  if (longEnough && classes < 2 && p.length < 20) { score = Math.min(score, 1); tips.push("mix"); }
  if (classes < 3 && longEnough && p.length < 18) tips.push("mix");
  if (repeats || sequence) { score = Math.min(score, 1); tips.push("repeats"); }
  if (common) { score = Math.min(score, 1); tips.push("common"); }
  if (personalHit) { score = Math.min(score, 1); tips.push("personal"); }
  if (!longEnough) score = Math.min(score, 1);
  return { score: score as Strength["score"], longEnough, tips: Array.from(new Set(tips)) };
}
