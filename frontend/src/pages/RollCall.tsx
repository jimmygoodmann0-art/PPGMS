import { useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import { useFetch } from "../api/useFetch";
import { Chip, ErrorNotice, Field, Loading, Notice, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";

interface Named { code: string; name_en: string; name_so: string }
interface Horin extends Named { id: string }
interface Person {
  id: string; full_name: string; service_number: string; rank: Named;
  attendance: { status: Mark } | null; leave: Named | null;
}
type Mark = "present" | "absent" | "on_leave";

/** One-tap roll call for a Horin leader. Everyone starts as Present (approved leave starts as On leave); change only the exceptions
 * and save once. Saved through the normal attendance record endpoint, so the same checks and audit apply. */
export function RollCall() {
  const { t, lang } = useI18n();
  const mine = useFetch<{ date: string; results: Horin[] }>("/attendance/my-horin/");
  const [unit, setUnit] = useState("");
  const [people, setPeople] = useState<Person[] | null>(null);
  const [marks, setMarks] = useState<Record<string, { status: Mark; reason: string }>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: "error" | "info"; text: string } | null>(null);
  const reasons = useFetch<{ results: (Named & { requires_document: boolean })[] }>("/attendance/reasons/");
  const label = (x: Named) => (lang === "so" ? x.name_so || x.name_en : x.name_en);
  const chosen = unit || mine.data?.results[0]?.id || "";
  const day = mine.data?.date ?? "";

  async function load(id: string) {
    setPeople(null); setMarks({});
    try {
      const r = await api<{ results: Person[] }>(`/attendance/roll/?org_unit=${id}&date=${day}`);
      setPeople(r.results);
    } catch (e) { setMsg({ kind: "error", text: e instanceof ApiError ? e.message : t("roll.failed") }); setPeople([]); }
  }
  useEffect(() => { if (chosen && day) void load(chosen); }, [chosen, day]);

  const open = (people ?? []).filter((p) => !p.attendance);
  const markOf = (p: Person) => marks[p.id] ?? { status: (p.leave ? "on_leave" : "present") as Mark, reason: "" };
  const count = (s: Mark) => open.filter((p) => markOf(p).status === s).length;
  const missingReason = open.some((p) => markOf(p).status === "absent" && !markOf(p).reason);

  async function save() {
    setBusy(true); setMsg(null);
    const entries = open.map((p) => {
      const m = markOf(p);
      return { personnel: p.id, status: m.status, reason: m.status === "absent" ? m.reason : undefined };
    });
    try {
      await api("/attendance/record/", { method: "POST", body: { org_unit: chosen, date: day, entries } });
      setMsg({ kind: "info", text: t("roll.saved", { n: entries.length }) });
      await load(chosen);
    } catch (e) {
      setMsg({ kind: "error", text: e instanceof ApiError ? e.message : t("roll.failed") });
    } finally { setBusy(false); }
  }

  return (
    <section>
      <PageHeader title={t("roll.title")} subtitle={day} />
      <ErrorNotice error={mine.error ?? reasons.error} />
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      {mine.data && mine.data.results.length === 0 && <Notice kind="warn">{t("roll.noHorin")}</Notice>}
      {mine.data && mine.data.results.length > 1 && (
        <Field label={t("roll.horin")}>
          <select value={chosen} onChange={(e) => setUnit(e.target.value)}>
            {mine.data.results.map((h) => <option key={h.id} value={h.id}>{label(h)}</option>)}
          </select>
        </Field>
      )}
      {chosen && people === null && <Loading />}
      {open.length > 0 && <p className="muted">{t("roll.hint")}</p>}
      <ul className="list">
        {(people ?? []).map((p) => {
          const m = markOf(p);
          const done = p.attendance?.status;
          return (
            <li key={p.id} className="item">
              <strong>{p.full_name}</strong>
              <span className="muted"> · {p.service_number} · {label(p.rank)}</span>
              {done ? <div><Chip tone={done === "absent" ? "bad" : "approved"}>{t(`roll.${done}`)}</Chip></div> : (
                <div className="row" style={{ gap: 8, flexWrap: "wrap", marginTop: 6 }}>
                  {(["present", "absent", "on_leave"] as Mark[]).map((s) => (
                    <button key={s} type="button" aria-pressed={m.status === s} style={{ minHeight: 44, fontWeight: m.status === s ? 700 : 400,
                      outline: m.status === s ? "3px solid currentColor" : "none" }} onClick={() => setMarks({ ...marks, [p.id]: { status: s, reason: m.reason } })}>
                      {m.status === s ? "\u2713 " : ""}{t(`roll.${s}`)}
                    </button>
                  ))}
                  {m.status === "absent" && (
                    <select aria-label={t("roll.reason")} value={m.reason} onChange={(e) => setMarks({ ...marks, [p.id]: { status: "absent", reason: e.target.value } })}>
                      <option value="">{t("roll.reason")}</option>
                      {reasons.data?.results.filter((r) => !r.requires_document).map((r) => <option key={r.code} value={r.code}>{label(r)}</option>)}
                    </select>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      {people && people.length > 0 && open.length === 0 && <Notice kind="info">{t("roll.done")}</Notice>}
      {open.length > 0 && (
        <button type="button" onClick={save} disabled={busy || missingReason} style={{ width: "100%", minHeight: 52, position: "sticky", bottom: 8 }}>
          {t("roll.save", { p: count("present"), a: count("absent"), l: count("on_leave") })}
        </button>
      )}
    </section>
  );
}
