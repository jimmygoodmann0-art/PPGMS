import { useState } from "react";
import { useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import { useFetch } from "../api/useFetch";
import { Chip, ErrorNotice, Loading, Notice, PageHeader } from "../components/ui";
import { useI18n, type Key } from "../i18n";

interface Flag { id: string; full_name: string; service_number: string; unit: string; flags: string[] }
interface Card { full_name: string; service_number: string; status: string; rank: string; unit: string; photo: string | null; last_checked: string | null }

/** People to check before pay: no recent presence, not seen in person, or sharing a phone number. Flags only; pay is not changed. */
export function Presence() {
  const { t } = useI18n();
  const list = useFetch<{ results: Flag[] }>("/presence/flags/");
  return (
    <section>
      <PageHeader title={t("presence.title")} actions={<a href="/api/v1/presence/cards.pdf" download>{t("presence.cards")}</a>} />
      <p className="muted">{t("presence.hint")}</p>
      <ErrorNotice error={list.error} />
      {list.loading && !list.data ? <Loading /> : null}
      {list.data?.results.length === 0 && <Notice>{t("presence.clear")}</Notice>}
      <ul className="list">
        {list.data?.results.map((f) => (
          <li key={f.id} className="item">
            <strong>{f.full_name}</strong><span className="muted"> · {f.service_number} · {f.unit}</span>
            <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>{f.flags.map((c) => <Chip key={c} tone="warn">{t(`presence.${c}` as Key)}</Chip>)}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Opened by scanning an ID card with the phone camera. Compare the face with the photo, then confirm. */
export function ScannedCard() {
  const { t } = useI18n();
  const { token } = useParams();
  const card = useFetch<Card>(`/presence/card/${token}/`);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  async function confirm() {
    try { await api(`/presence/card/${token}/`, { method: "POST", body: {} }); setDone(true); }
    catch (e) { setError(e instanceof ApiError ? e.message : t("presence.failed")); }
  }
  const c = card.data;
  return (
    <section>
      <PageHeader title={t("presence.cardTitle")} />
      {card.error ? <Notice kind="error">{t("presence.badCard")}</Notice> : null}
      {c && (
        <div className="item">
          {c.photo ? <img src={c.photo} alt={c.full_name} style={{ maxWidth: 220, width: "100%" }} /> : <Notice kind="warn">{t("presence.no_photo")}</Notice>}
          <h2>{c.full_name}</h2>
          <p>{c.rank} · {c.service_number} · {c.unit}</p>
          {c.status !== "active" && <Notice kind="error">{t("presence.notActive")}: {c.status}</Notice>}
          {error && <Notice kind="error">{error}</Notice>}
          {done ? <Notice>{t("presence.confirmed")}</Notice>
            : <button type="button" onClick={confirm} style={{ width: "100%", minHeight: 52 }}>{t("presence.confirm")}</button>}
        </div>
      )}
    </section>
  );
}
