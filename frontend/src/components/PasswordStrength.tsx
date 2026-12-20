import { useI18n, type Key } from "../i18n";
import { passwordStrength } from "../lib/passwordStrength";

const TONE = ["var(--line, #ccc)", "var(--brick, #b3261e)", "var(--amber, #b26a00)", "var(--ok, #2e7d32)", "var(--ok, #2e7d32)"];

/** A strength bar under a new-password field. Guidance only; the server enforces the rules. */
export function PasswordStrength({ password, personal = [] }: { password: string; personal?: string[] }) {
  const { t } = useI18n();
  if (!password) return null;
  const s = passwordStrength(password, personal);
  return (
    <div style={{ margin: ".25rem 0 .75rem" }} aria-live="polite">
      <div role="meter" aria-valuemin={0} aria-valuemax={4} aria-valuenow={s.score} aria-label={t("pwmeter.label")}
           style={{ display: "flex", gap: 4 }}>
        {[1, 2, 3, 4].map((i) => (
          <span key={i} style={{ flex: 1, height: 6, borderRadius: 3, background: i <= s.score ? TONE[s.score] : "var(--line, #ccc)", opacity: i <= s.score ? 1 : 0.35 }} />
        ))}
      </div>
      <div className="muted small">
        <b>{t(`pwmeter.s${s.score}` as Key)}</b>
        {s.tips.length > 0 && <> · {s.tips.map((x) => t(`pwmeter.tip.${x}` as Key)).join(" · ")}</>}
      </div>
    </div>
  );
}
