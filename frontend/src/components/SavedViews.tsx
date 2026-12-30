import { useEffect, useRef, useState, type FormEvent } from "react";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";

export type ViewState = Record<string, string | number | boolean>;
type SavedView = { id: string; name: string; state: ViewState };

const MAX_VIEWS = 12;
const read = (store: Storage, key: string): string | null => { try { return store.getItem(key); } catch { return null; } };
const write = (store: Storage, key: string, value: string) => { try { store.setItem(key, value); } catch { /* storage full or blocked: views just do not persist */ } };

function parseViews(raw: string | null): SavedView[] {
  try {
    const list = JSON.parse(raw ?? "[]") as unknown;
    return Array.isArray(list) ? (list as SavedView[]).filter((v) => v && typeof v.id === "string" && typeof v.name === "string" && v.state && typeof v.state === "object") : [];
  } catch { return []; }
}

/** The field appears because the user pressed Save, so the cursor goes straight to it. */
const focusOnOpen = (el: HTMLInputElement | null) => el?.focus();

/**
 * Saved filter views for a list page, plus "back to where you were": the page's filters are remembered for the session, so
 * coming back from a person, a report or any detail page restores them.
 *
 * Views are stored in this browser, per signed-in user and page (they hold filter choices, never data). The page passes its
 * filters as `current` and applies a stored set with `apply`. Set `restore` false when the page was opened with its own filters
 * in the address (a link should win over memory).
 */
export function SavedViews({ pageKey, current, apply, hasFilters, restore = true }:
  { pageKey: string; current: ViewState; apply: (s: ViewState) => void; hasFilters: boolean; restore?: boolean }) {
  const { t } = useI18n();
  const { me } = useAuth();
  const owner = me?.id ?? "anon";
  const viewsKey = `duuje:views:${owner}:${pageKey}`;
  const lastKey = `duuje:last:${owner}:${pageKey}`;

  const [views, setViews] = useState<SavedView[]>(() => parseViews(read(localStorage, viewsKey)));
  const [selected, setSelected] = useState("");
  const [naming, setNaming] = useState(false);
  const [name, setName] = useState("");

  // Back to where you were: restore the last filters once, then keep them up to date.
  const applyRef = useRef(apply);
  applyRef.current = apply;
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const last = restore ? read(sessionStorage, lastKey) : null;
    if (last) { try { applyRef.current(JSON.parse(last) as ViewState); } catch { /* ignore a damaged memory */ } }
    setReady(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const snapshot = JSON.stringify(current);
  useEffect(() => { if (ready) write(sessionStorage, lastKey, snapshot); }, [ready, lastKey, snapshot]);

  const persist = (next: SavedView[]) => { setViews(next); write(localStorage, viewsKey, JSON.stringify(next)); };
  const choose = (id: string) => {
    setSelected(id);
    const view = views.find((v) => v.id === id);
    if (view) apply(view.state);
  };
  const save = (e: FormEvent) => {
    e.preventDefault();
    const label = name.trim().slice(0, 40);
    if (!label) return;
    const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
    persist([{ id, name: label, state: current }, ...views].slice(0, MAX_VIEWS));
    setSelected(id); setName(""); setNaming(false);
  };
  const remove = () => { persist(views.filter((v) => v.id !== selected)); setSelected(""); };

  if (views.length === 0 && !hasFilters) return null;
  return (
    <div className="row" style={{ alignItems: "end", flexWrap: "wrap", gap: ".5rem", margin: "0 0 .75rem" }}>
      {views.length > 0 && (
        <label className="field" style={{ margin: 0 }}>
          <span>{t("sv.label")}</span>
          <select value={selected} onChange={(e) => choose(e.target.value)}>
            <option value="">{t("sv.choose")}</option>
            {views.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
        </label>
      )}
      {selected && <button type="button" className="secondary" onClick={remove}>{t("sv.delete")}</button>}
      {hasFilters && !naming && views.length < MAX_VIEWS && <button type="button" className="secondary" onClick={() => setNaming(true)}>{t("sv.save")}</button>}
      {naming && (
        <form className="row" style={{ alignItems: "end", gap: ".5rem" }} onSubmit={save}>
          <label className="field" style={{ margin: 0 }}>
            <span>{t("sv.name")}</span>
            <input value={name} maxLength={40} ref={focusOnOpen} onChange={(e) => setName(e.target.value)} />
          </label>
          <button type="submit" disabled={!name.trim()}>{t("sv.confirm")}</button>
          <button type="button" className="secondary" onClick={() => { setNaming(false); setName(""); }}>{t("common.cancel")}</button>
        </form>
      )}
    </div>
  );
}
