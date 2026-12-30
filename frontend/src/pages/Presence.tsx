import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { DataTable, type Column } from "../components/DataTable";
import { FilterBar } from "../components/FilterBar";
import { Icon } from "../components/Icon";
import { statusTone } from "../components/status";
import { Chip, ErrorNotice, formatDate, Loading, Notice, PageHeader } from "../components/ui";
import { useI18n, type Key } from "../i18n";

const FLAGS = ["never_present_recently", "not_verified_in_person", "shared_phone"] as const;
type FlagCode = (typeof FLAGS)[number];
interface Flag { id: string; full_name: string; service_number: string | null; unit: string; flags: FlagCode[] }
interface Card { full_name: string; service_number: string | null; status: string; rank: string; unit: string; photo: string | null; last_checked: string | null }

/** People to check before pay: no recent presence, not seen in person, or sharing a phone number. Flags only; pay is not changed. */
export function Presence() {
  const { t } = useI18n();
  const { can } = useAuth();
  const list = useFetch<{ results: Flag[] }>("/presence/flags/");
  const [q, setQ] = useState("");
  const [flag, setFlag] = useState("");
  const [unit, setUnit] = useState("");
  const all = useMemo(() => list.data?.results ?? [], [list.data]);
  const units = useMemo(() => [...new Set(all.map((f) => f.unit))].sort(), [all]);
  const needle = q.trim().toLowerCase();
  const rows = all.filter((f) => (!flag || f.flags.includes(flag as FlagCode)) && (!unit || f.unit === unit)
    && (!needle || f.full_name.toLowerCase().includes(needle) || (f.service_number ?? "").toLowerCase().includes(needle)));
  const openRecord = can("personnel.view") || can("personnel.view_team");
  const reset = () => { setQ(""); setFlag(""); setUnit(""); };

  const columns: Column<Flag>[] = [
    { id: "person", header: t("pers.fullName"), width: 230, locked: true, sort: (f) => f.full_name,
      cell: (f) => (openRecord ? <Link to={`/personnel/${f.id}`}>{f.full_name}</Link> : f.full_name) },
    { id: "number", header: t("pers.serviceNumber"), width: 140, sort: (f) => f.service_number, cell: (f) => f.service_number || "-" },
    { id: "unit", header: t("pers.unit"), width: 200, sort: (f) => f.unit, cell: (f) => f.unit },
    { id: "flags", header: t("presence.why"), width: 420, sort: (f) => -f.flags.length,
      cell: (f) => <span className="chip-row">{f.flags.map((c) => <Chip key={c} tone="warn">{t(`presence.${c}` as Key)}</Chip>)}</span> },
  ];
  return (
    <section>
      <PageHeader title={t("presence.title")} subtitle={t("presence.hint")}
                  actions={<a className="btn secondary" href="/api/v1/presence/cards.pdf" download>{t("presence.cards")}</a>} />
      <ErrorNotice error={list.error} />
      {list.loading && !list.data ? <Loading variant="cards" /> : null}
      {list.data && all.length === 0 && (
        <div className="panel allclear"><span className="ico ok"><Icon name="check" size={18} /></span><h2>{t("presence.clear")}</h2></div>
      )}
      {all.length > 0 && (
        <>
          <div className="kpis kpis-3" role="group" aria-label={t("presence.filterFlag")}>
            {FLAGS.map((c) => {
              const n = all.filter((f) => f.flags.includes(c)).length;
              return (
                <button key={c} type="button" className={`kpi kpi-btn ${n > 0 ? "warn" : "zero"}`} aria-pressed={flag === c} onClick={() => setFlag(flag === c ? "" : c)}>
                  <span className="num">{n}</span><span className="lbl">{t(`presence.${c}` as Key)}</span>
                </button>
              );
            })}
          </div>
          <FilterBar search={{ value: q, onChange: setQ, label: t("roll.find") }} onReset={reset}
            filters={[
              { id: "flag", label: t("presence.why"), value: flag, onChange: setFlag, options: FLAGS.map((c) => ({ value: c, label: t(`presence.${c}` as Key) })) },
              { id: "unit", label: t("pers.unit"), value: unit, onChange: setUnit, options: units.map((u) => ({ value: u, label: u })) },
            ]} />
          <DataTable id="presence" caption={t("presence.title")} columns={columns} rows={rows} rowKey={(f) => f.id} clientPageSize={25}
                     filtered={!!(needle || flag || unit)} onReset={reset} empty={{ icon: "check", title: t("presence.clear") }} />
        </>
      )}
    </section>
  );
}

/** Opened by scanning an ID card with the phone camera. Compare the face with the photo, then confirm. */
export function ScannedCard() {
  const { t, tr, lang } = useI18n();
  const { token } = useParams();
  const card = useFetch<Card>(`/presence/card/${token}/`);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function confirm() {
    setBusy(true); setError("");
    try { await api(`/presence/card/${token}/`, { method: "POST", body: {} }); setDone(true); }
    catch (e) { setError(e instanceof ApiError ? e.message : t("presence.failed")); }
    finally { setBusy(false); }
  }
  const c = card.data;
  return (
    <section className="scan-card">
      <PageHeader title={t("presence.cardTitle")} />
      {card.loading && !c ? <Loading /> : null}
      {card.error ? <Notice kind="error">{t("presence.badCard")}</Notice> : null}
      {c && (
        <div className="card">
          {c.photo ? <img src={c.photo} alt={c.full_name} /> : <Notice kind="warn">{t("presence.no_photo")}</Notice>}
          <h2>{c.full_name}</h2>
          <p>{[c.rank, c.service_number, c.unit].filter(Boolean).join(" · ")}</p>
          <p><Chip tone={statusTone(c.status)}>{tr(`pstatus.${c.status}`) ?? c.status}</Chip></p>
          <p className="muted">{c.last_checked ? t("presence.lastChecked", { date: formatDate(c.last_checked, lang) }) : t("presence.neverChecked")}</p>
          {c.status !== "active" && <Notice kind="error">{t("presence.notActive")}</Notice>}
          {error && <Notice kind="error">{error}</Notice>}
          {done
            ? <div className="scan-done" role="status"><Icon name="check" size={40} /><strong>{t("presence.confirmed")}</strong><span>{c.full_name}</span></div>
            : <button type="button" className="big" disabled={busy} onClick={() => void confirm()}>{t("presence.confirm")}</button>}
        </div>
      )}
    </section>
  );
}
