import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { useI18n, type Key } from "../i18n";

/** A trail above deep pages (Personnel > a person, Reports > a report ...). Pages give their own name with useCrumbTitle(); the
 *  list a person came from is linked with the filters it had (remembered for the session), so "back" lands where they were. */

type Crumb = { to?: string; key?: Key; dynamic?: boolean; at?: string };
type Rule = { re: RegExp; trail: (m: RegExpMatchArray) => Crumb[] };

const P = { to: "/personnel", key: "nav.personnel" as Key };
const R = { to: "/reports", key: "nav.reports" as Key };
const U = { to: "/users", key: "nav.users" as Key };
const RULES: Rule[] = [
  { re: /^\/personnel\/new$/, trail: () => [P, { key: "crumb.new" }] },
  { re: /^\/personnel\/import$/, trail: () => [P, { key: "crumb.import" }] },
  { re: /^\/personnel\/reporting-lines$/, trail: () => [P, { key: "crumb.reportingLines" }] },
  { re: /^\/personnel\/[^/]+$/, trail: () => [P, { dynamic: true }] },
  { re: /^\/reports\/new$/, trail: () => [R, { key: "crumb.new" }] },
  { re: /^\/reports\/([^/]+)\/edit$/, trail: (m) => [R, { to: `/reports/${m[1]}`, dynamic: true, at: `/reports/${m[1]}` }, { key: "crumb.edit" }] },
  { re: /^\/reports\/[^/]+$/, trail: () => [R, { dynamic: true }] },
  { re: /^\/users\/import$/, trail: () => [U, { key: "crumb.import" }] },
  { re: /^\/users\/review$/, trail: () => [U, { key: "crumb.review" }] },
  { re: /^\/users\/[^/]+$/, trail: () => [U, { dynamic: true }] },
  { re: /^\/units\/([^/]+)\/departments\/[^/]+$/, trail: (m) => [{ to: "/units", key: "nav.units" }, { to: `/units/${m[1]}`, dynamic: true, at: `/units/${m[1]}` }, { dynamic: true }] },
  { re: /^\/units\/[^/]+$/, trail: () => [{ to: "/units", key: "nav.units" }, { dynamic: true }] },
  { re: /^\/vehicles\/[^/]+$/, trail: () => [{ to: "/vehicles", key: "nav.vehicles" }, { dynamic: true }] },
  { re: /^\/equipment\/[^/]+$/, trail: () => [{ to: "/equipment", key: "nav.equipment" }, { dynamic: true }] },
  { re: /^\/credentials\/[^/]+$/, trail: () => [{ to: "/credentials", key: "nav.credentials" }, { dynamic: true }] },
  { re: /^\/logistics\/(stock|assets|reconciliations)\/[^/]+$/, trail: () => [{ to: "/logistics", key: "nav.logistics" }, { dynamic: true }] },
  { re: /^\/training\/records\/[^/]+$/, trail: () => [{ to: "/training", key: "nav.training" }, { dynamic: true }] },
];
const LISTS = new Set(["/personnel", "/reports", "/users", "/units", "/vehicles", "/equipment", "/credentials", "/logistics", "/training"]);
const memo = (path: string) => `duuje:crumb:${path}`;

const Ctx = createContext<{ titles: Record<string, string>; setTitle: (path: string, title: string) => void }>({ titles: {}, setTitle: () => undefined });

export function CrumbProvider({ children }: { children: ReactNode }) {
  const [titles, setTitles] = useState<Record<string, string>>({});
  const setTitle = useCallback((path: string, title: string) => setTitles((old) => (old[path] === title ? old : { ...old, [path]: title })), []);
  const value = useMemo(() => ({ titles, setTitle }), [titles, setTitle]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

/** Call from a detail page with the record's name once it is loaded; it becomes the last crumb. */
export function useCrumbTitle(title: string | null | undefined) {
  const { setTitle } = useContext(Ctx);
  const { pathname } = useLocation();
  useEffect(() => { if (title) setTitle(pathname, title); }, [title, pathname, setTitle]);
}

function remembered(path: string): string {
  try { return sessionStorage.getItem(memo(path)) ?? ""; } catch { return ""; }
}

export function Breadcrumbs() {
  const { t } = useI18n();
  const { pathname, search } = useLocation();
  const { titles } = useContext(Ctx);
  useEffect(() => {
    if (!LISTS.has(pathname)) return;
    try { if (search) sessionStorage.setItem(memo(pathname), search); else sessionStorage.removeItem(memo(pathname)); } catch { /* storage unavailable: no memory, still works */ }
  }, [pathname, search]);

  const rule = RULES.find((r) => r.re.test(pathname));
  if (!rule) return null;
  const trail = rule.trail(pathname.match(rule.re)!);
  return (
    <nav className="crumbs" aria-label={t("crumb.trail")}>
      <ol>
        {trail.map((c, i) => {
          const label = c.key ? t(c.key) : titles[c.at ?? pathname] ?? t("crumb.record");
          const last = i === trail.length - 1;
          return (
            <li key={i}>
              {last || !c.to ? <span aria-current={last ? "page" : undefined}>{label}</span> : <Link to={`${c.to}${LISTS.has(c.to) ? remembered(c.to) : ""}`}>{label}</Link>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
