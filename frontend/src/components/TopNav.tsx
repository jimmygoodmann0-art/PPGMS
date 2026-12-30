import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useI18n, type Key } from "../i18n";
import { Icon, type IconName } from "./Icon";

interface Item { to: string; label: Key; icon: IconName; match?: string[]; go?: string }
interface Section { key: string; title?: Key; items: Item[] }

/** Opened often enough to have their own place in the bar; the rest sit in a menu named after their section. */
const DIRECT = ["/", "/units", "/attendance", "/logistics"];
/** Already in the header as the bell. */
const ELSEWHERE = ["/notifications"];

/** Computers: the menu as a bar across the top. The caller has already removed what this person may not see. */
export function TopNav({ sections, isHere }: { sections: Section[]; isHere: (to: string) => boolean }) {
  const { t } = useI18n();
  const { pathname } = useLocation();
  const [open, setOpen] = useState<string | null>(null);
  const nav = useRef<HTMLElement>(null);
  const here = (i: Item) => (i.match ?? [i.to]).some(isHere);

  useEffect(() => { setOpen(null); }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const outside = (e: Event) => { if (!nav.current?.contains(e.target as Node)) setOpen(null); };
    const key = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      nav.current?.querySelector<HTMLElement>("[aria-expanded=true]")?.focus();
      setOpen(null);
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("focusin", outside); document.removeEventListener("keydown", key); };
  }, [open]);

  const direct = (i: Item) => (
    <Link key={i.to} className={`tn${here(i) ? " active" : ""}`} to={i.go ?? i.to} aria-current={here(i) ? "page" : undefined} onClick={() => setOpen(null)}>{t(i.label)}</Link>
  );
  return (
    <nav className="topnav" aria-label={t("nav.label")} ref={nav}>
      {sections.map((s, n) => {
        const items = s.items.filter((i) => !ELSEWHERE.includes(i.to));
        const rest = items.filter((i) => !DIRECT.includes(i.to));
        return (
          <div key={s.key} style={{ display: items.length ? "flex" : "none" }}>
            {items.filter((i) => DIRECT.includes(i.to)).map(direct)}
            {rest.length === 1 || !s.title ? rest.map(direct) : rest.length > 1 && (
              <div className="tn-group">
                <button type="button" className={`tn${rest.some(here) ? " active" : ""}`} aria-expanded={open === s.key} aria-controls={`tn-${s.key}`}
                        onClick={() => setOpen(open === s.key ? null : s.key)}>
                  {t(s.title)}<Icon name="chevronDown" size={14} />
                </button>
                <div id={`tn-${s.key}`} className={`tn-pop${n > sections.length / 2 ? " end" : ""}`} hidden={open !== s.key}>
                  {rest.map((i) => (
                    <Link key={i.to} className={here(i) ? "active" : undefined} to={i.go ?? i.to} aria-current={here(i) ? "page" : undefined} onClick={() => setOpen(null)}>
                      <Icon name={i.icon} size={18} />{t(i.label)}
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })}
    </nav>
  );
}
