import { useEffect, useState } from "react";
import { api, ApiError } from "../api/client";
import { useFetch } from "../api/useFetch";
import { Chip, ErrorNotice, Field, Loading, Notice, PageHeader } from "../components/ui";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";

interface Named { code: string; name_en: string; name_so: string }
interface Horin extends Named { id: string }
interface Person {
  id: string; full_name: string; service_number: string; rank: Named;
  attendance: { status: Mark } | null; leave: Named | null;
}
type Mark = "present" | "absent" | "on_leave";

/* Roll calls saved while there is no signal wait on this phone, per signed-in user, and are sent when the signal returns.
 * Only ids, status and reason codes are stored: no names. */
interface Queued { org_unit: string; date: string; entries: { personnel: string; status: Mark; reason?: string }[] }
const readQueue = (key: string): Queued[] => { try { return JSON.parse(localStorage.getItem(key) ?? "[]") as Queued[]; } catch { return []; } };
const writeQueue = (key: string, q: Queued[]) => {
  try { if (q.length) localStorage.setItem(key, JSON.stringify(q)); else localStorage.removeItem(key); return true; } catch { return false; }
};
/** No connection, or the server is unavailable or waking up: worth keeping and trying again. */
const retryable = (e: unknown) => !(e instanceof ApiError) || e.status === 0 || e.status >= 500;

/** One-tap roll call for a Horin leader. Everyone starts as Present (approved leave starts as On leave); change only the exceptions
 * and save once. Saved through the normal attendance record endpoint, so the same checks and audit apply. */
export function RollCall() {
  const { t, lang } = useI18n();
  const { me } = useAuth();
  const queueKey = `ppgms.rollqueue.${me?.id ?? ""}`;
  const [queued, setQueued] = useState<Queued[]>(() => readQueue(queueKey));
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

  async function flush() {
    let sent = 0;
    for (const item of readQueue(queueKey)) {
      try {
        await api("/attendance/record/", { method: "POST", body: item });
        sent += item.entries.length;
      } catch (e) {
        // still offline, or signed out: keep it for later
        if (retryable(e) || (e instanceof ApiError && (e.status === 401 || e.status === 403))) break;
        setMsg({ kind: "error", text: t("roll.queueRefused", { date: item.date }) });  // e.g. someone else recorded that day
      }
      writeQueue(queueKey, readQueue(queueKey).filter((q) => !(q.org_unit === item.org_unit && q.date === item.date)));
    }
    setQueued(readQueue(queueKey));
    if (sent) { setMsg({ kind: "info", text: t("roll.saved", { n: sent }) }); if (chosen) void load(chosen); }
  }
  useEffect(() => {
    void flush();
    const again = () => { void flush(); };
    window.addEventListener("online", again);
    const timer = window.setInterval(() => { if (readQueue(queueKey).length) again(); }, 30000);
    return () => { window.removeEventListener("online", again); window.clearInterval(timer); };
  }, [queueKey, chosen]);
  const waiting = queued.some((q) => q.org_unit === chosen && q.date === day);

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
      const next = [...readQueue(queueKey).filter((q) => !(q.org_unit === chosen && q.date === day)), { org_unit: chosen, date: day, entries }];
      if (retryable(e) && writeQueue(queueKey, next)) setQueued(next);
      else setMsg({ kind: "error", text: e instanceof ApiError ? e.message : t("roll.failed") });
    } finally { setBusy(false); }
  }

  return (
    <section>
      <PageHeader title={t("roll.title")} subtitle={day} />
      <ErrorNotice error={mine.error ?? reasons.error} />
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      {queued.length > 0 && <Notice kind="warn">{t("roll.queued", { n: queued.reduce((n, q) => n + q.entries.length, 0) })}</Notice>}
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
      {open.length > 0 && !waiting && (
        <button type="button" onClick={save} disabled={busy || missingReason} style={{ width: "100%", minHeight: 52, position: "sticky", bottom: 8 }}>
          {t("roll.save", { p: count("present"), a: count("absent"), l: count("on_leave") })}
        </button>
      )}
    </section>
  );
}
