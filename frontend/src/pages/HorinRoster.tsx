import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api/client";
import { useFetch } from "../api/useFetch";
import { Chip, ErrorNotice, Field, Loading, Notice, PageHeader } from "../components/ui";
import { useI18n, type Key } from "../i18n";

interface Rank { code: string; name_en: string; name_so: string; abbreviation?: string }
interface Member { id: string; service_number: string; full_name: string; status: string; rank: Rank }
interface Unit { id: string; code: string; name_en: string; name_so: string }
interface RosterHorin { unit: Unit; city?: Unit; serving: number; members: Member[] }
interface Office { filled: boolean; person: { id: string; full_name: string; rank: Rank } | null }
interface OverviewHorin {
  unit: Unit; city: Unit; strength: number; by_status: Record<string, number>;
  available_today: number | null; on_approved_leave_today: number | null;
  commander: Office; deputy: Office; gaps: string[]; not_senior: { id: string; full_name: string; role: string }[];
}
interface Overview { command: { name_en: string; name_so: string; commander: Office; deputy: Office } | null; horin: OverviewHorin[] }

const GAP_KEYS: Record<string, Key> = {
  commander_vacant: "horin.gap.commander_vacant", deputy_vacant: "horin.gap.deputy_vacant",
  commander_not_senior_to_members: "horin.gap.commander_not_senior", deputy_not_senior_to_members: "horin.gap.deputy_not_senior",
  deputy_outranks_commander: "horin.gap.deputy_outranks",
};

/** Escort and reserve Horin: readiness today, leadership offices and gaps, and moving people between Horin (reserve activation).
 * Live data only. A move uses the same checks, history and audit as an ordinary transfer; the reason is required and kept. */
export function HorinRoster() {
  const { t, lang } = useI18n();
  const roster = useFetch<{ horin: RosterHorin[] }>("/personnel/horin-roster/");
  const overview = useFetch<Overview>("/personnel/horin-overview/");
  const [picked, setPicked] = useState<Record<string, boolean>>({});
  const [target, setTarget] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: "error" | "info"; text: string } | null>(null);

  const label = (u: { name_en: string; name_so: string }) => (lang === "so" ? u.name_so || u.name_en : u.name_en);
  const rankLabel = (r: Rank) => `${lang === "so" ? r.name_so || r.name_en : r.name_en}${r.abbreviation ? ` (${r.abbreviation})` : ""}`;
  const chosen = Object.keys(picked).filter((k) => picked[k]);
  const horins = roster.data?.horin ?? [];

  async function move(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setMsg(null);
    try {
      const r = await api<{ count: number }>("/personnel/horin-move/", { method: "POST", body: { personnel: chosen, org_unit: target, reason } });
      setMsg({ kind: "info", text: t("horin.moved", { n: r.count }) });
      setPicked({}); setReason(""); roster.reload(); overview.reload();
    } catch (err) {
      setMsg({ kind: "error", text: err instanceof ApiError ? err.message : t("horin.moveFailed") });
    } finally { setBusy(false); }
  }

  const office = (o: Office, key: Key) => (
    <div><span className="muted">{t(key)}: </span>{o.filled && o.person ? `${o.person.full_name} · ${rankLabel(o.person.rank)}` : <Chip tone="warn">{t("horin.vacant")}</Chip>}</div>
  );

  return (
    <section>
      <PageHeader title={t("horin.title")} />
      <p className="muted">{t("horin.hint")}</p>
      <ErrorNotice error={roster.error ?? overview.error} />
      {(roster.loading && !roster.data) ? <Loading /> : null}
      {overview.data?.command && (
        <div className="item">
          <h2>{label(overview.data.command)}</h2>
          {office(overview.data.command.commander, "horin.commander")}
          {office(overview.data.command.deputy, "horin.deputy")}
        </div>
      )}
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      {horins.map((h) => {
        const o = overview.data?.horin.find((x) => x.unit.id === h.unit.id);
        return (
          <div key={h.unit.id} className="item">
            <div className="row row-between">
              <h2>{h.city ? `${label(h.city)} · ` : ""}{label(h.unit)}</h2>
              <Chip tone="approved">{t("horin.serving")}: {h.serving}</Chip>
            </div>
            {o && (
              <>
                <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
                  {o.available_today !== null && <Chip tone="approved">{t("horin.available")}: {o.available_today}</Chip>}
                  {o.on_approved_leave_today !== null && <Chip>{t("horin.onLeave")}: {o.on_approved_leave_today}</Chip>}
                  {Object.entries(o.by_status).filter(([s]) => s !== "active").map(([s, n]) => <Chip key={s} tone="warn">{s}: {n}</Chip>)}
                </div>
                {office(o.commander, "horin.commander")}
                {office(o.deputy, "horin.deputy")}
                {o.gaps.map((g) => <Notice key={g} kind="warn">{GAP_KEYS[g] ? t(GAP_KEYS[g]) : g}</Notice>)}
                {o.not_senior.length > 0 && <p className="muted">{t("horin.notSenior")}: {o.not_senior.map((m) => m.full_name).join(", ")}</p>}
              </>
            )}
            {h.members.length === 0 ? <p className="muted">{t("horin.none")}</p> : (
              <ul className="list">
                {h.members.map((m) => (
                  <li key={m.id} className="item">
                    <label>
                      <input type="checkbox" aria-label={t("horin.select")} checked={!!picked[m.id]}
                        onChange={(e) => setPicked({ ...picked, [m.id]: e.target.checked })} />{" "}
                      <strong>{m.full_name}</strong>
                      <span className="muted"> · {m.service_number} · {rankLabel(m.rank)}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </div>
        );
      })}
      {chosen.length > 0 && (
        <form className="item" onSubmit={move}>
          <h2>{t("horin.moveTitle", { n: chosen.length })}</h2>
          <Field label={t("horin.moveTo")}>
            <select value={target} onChange={(e) => setTarget(e.target.value)} required>
              <option value="">{t("horin.choose")}</option>
              {horins.map((h) => <option key={h.unit.id} value={h.unit.id}>{h.city ? `${label(h.city)} · ` : ""}{label(h.unit)}</option>)}
            </select>
          </Field>
          <Field label={t("horin.reason")}><input value={reason} onChange={(e) => setReason(e.target.value)} required maxLength={300} /></Field>
          <p className="muted">{t("horin.moveHint")}</p>
          <button type="submit" disabled={busy || !target || !reason.trim()}>{t("horin.moveGo")}</button>
        </form>
      )}
    </section>
  );
}
