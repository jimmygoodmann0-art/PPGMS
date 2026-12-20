import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";
import { ErrorNotice } from "./ui";

/** Account page: email alerts and a shortcut to the person's own personnel record. Language and theme live in the top bar. */
export function MyPreferences() {
  const { me, reload, can } = useAuth();
  const { t } = useI18n();
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const canEmailAlerts = Boolean(me?.features.notification_email);
  const hasRecord = Boolean(me?.personnel_id) && (can("personnel.view") || can("personnel.view_team"));
  if (!me || !(canEmailAlerts || hasRecord)) return null;

  async function setAlerts(on: boolean) {
    setBusy(true); setError(null);
    try { await api("/auth/me/", { method: "PATCH", body: { notify_email: on } }); await reload(); }
    catch (e) { setError(e); }
    finally { setBusy(false); }
  }

  return (
    <section className="card">
      <h2>{t("pref.title")}</h2>
      <ErrorNotice error={error} />
      <ul className="list">
        {canEmailAlerts && (
          <li className="item">
            <label>
              <input type="checkbox" checked={Boolean(me.notify_email)} disabled={busy || !me.email_verified}
                     onChange={(e) => void setAlerts(e.target.checked)} />{" "}
              {t("pref.emailAlerts")}
            </label>
            {!me.email_verified && <span className="muted"> · {t("pref.needVerified")}</span>}
          </li>
        )}
        {hasRecord && <li className="item"><Link to="/my-record">{t("pref.myRecord")}</Link></li>}
      </ul>
    </section>
  );
}
