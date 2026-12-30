import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api/client";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { Avatar } from "./Avatar";
import { useI18n, type Key } from "../i18n";
import { Breadcrumbs, CrumbProvider } from "./Breadcrumbs";
import { MfaPrompt } from "./MfaPrompt";
import { PasswordPrompt } from "./PasswordPrompt";
import { GlobalSearch, openSearch } from "./GlobalSearch";
import { StepUpDialog } from "./StepUpDialog";
import { Icon, type IconName } from "./Icon";
import { useMedia } from "./useMedia";
import { InstallButton } from "../pwa/install";
import { ThemeToggle } from "../theme/ThemeToggle";
import { PageBoundary } from "./PageBoundary";
import { Loading } from "./ui";
import { BottomBar, type BottomItem } from "./BottomBar";
import { searchableModules } from "../lib/search";

const SIDEBAR_KEY = "ppgms.sidebar";
const GROUPS_KEY = "ppgms.navgroups"; // names of the sidebar sections the user has folded away

type NavItem = { to: string; label: Key; icon: IconName; show: boolean; match?: string[]; go?: string };
/** One tab of a hub. `match` lists every path that keeps the tab highlighted; `go` is where the tab opens when that differs from `to`. */
type HubTab = { to: string; label: Key; show: boolean; match?: string[]; go?: string };
type Hub = { id: string; navTo: string; label: Key; icon: IconName; tabs: HubTab[] };

/** A second row of tabs inside one logistics category. Each tab keeps its own route and its own permission check. */
const SUB_HUBS: { id: string; label: Key; tabs: string[] }[] = [
  { id: "ammunition", label: "nav.hub.ammunition", tabs: ["/ammunition", "/accountability", "/ammo-control"] },
  { id: "weapons", label: "nav.hub.weapons", tabs: ["/weapons", "/inventories", "/holdings"] },
  { id: "vehicles", label: "nav.vehicles", tabs: ["/vehicles", "/vehicle-log", "/vehicle-tracking", "/equipment"] },
];

/** Which section each sidebar entry sits in; sections with no visible entry are not drawn. `title` is absent for the top block. */
const NAV_SECTIONS: { key: string; title?: Key; to: string[] }[] = [
  { key: "top", to: ["/", "/notifications"] },
  { key: "units", title: "nav.group.units", to: ["/units"] },
  { key: "people", title: "nav.group.people", to: ["/my-record", "/personnel", "/attendance", "/training", "/ranks", "/horin"] },
  { key: "pay", title: "nav.group.pay", to: ["/payroll", "/survivors"] },
  { key: "reporting", title: "nav.group.reporting", to: ["/reports", "/tasks"] },
  { key: "logistics", title: "nav.group.logistics", to: ["/logistics"] },
  { key: "admin", title: "nav.group.admin", to: ["/users", "/integrations", "/system-health", "/audit"] },
];

export function Layout() {
  const { me, can, logout } = useAuth();
  const { t, lang, setLang, name } = useI18n();

  const location = useLocation();
  const unread = useFetch<{ count: number }>("/notifications/unread-count/", { at: location.pathname });
  const count = unread.data?.count ?? 0;
  const logisticsAny = ["logistics.view", "logistics.restricted", "logistics.configure", "logistics.approve", "logistics.restricted_approve", "logistics.report"].some(can);
  const peopleView = can("personnel.view") || can("personnel.view_team");

  // Pages that live as tabs inside one sidebar entry. Same pages, same routes, same permission checks as when they were separate menu items.
  const hubs: Hub[] = [
    { id: "units", navTo: "/units", label: "nav.units", icon: "building", tabs: [
      { to: "/units", label: "nav.units", show: can("org.view") },
      { to: "/organization", label: "nav.tab.hierarchy", show: can("org.view") },
      { to: "/structure", label: "nav.structure", show: can("org.view") },
      { to: "/structure-changes", label: "nav.structureChanges", show: can("org.structure_propose") || can("org.structure_approve") },
    ] },
    { id: "personnel", navTo: "/personnel", label: "nav.personnel", icon: "users", tabs: [
      { to: "/personnel", label: "nav.personnel", show: peopleView },
      { to: "/search", label: "nav.tab.crossSearch", show: can("search.cross_service") },
      { to: "/change-requests", label: "nav.changeRequests", show: can("changes.propose") || can("changes.approve") },
      { to: "/promotion", label: "nav.promotion", show: can("promotion.view") },
      { to: "/fitness", label: "nav.fitness", show: can("fitness.view") },
      { to: "/credentials", label: "nav.credentials", show: can("credentials.view") },
      { to: "/personnel-report", label: "nav.personnelReport", show: can("personnel.view") },
    ] },
    { id: "attendance", navTo: "/attendance", label: "nav.attendanceRoster", icon: "calendar", tabs: [
      { to: "/attendance", label: "nav.attendance", show: can("attendance.view") },
      { to: "/roll-call", label: "nav.rollCall", show: can("attendance.record") },
      { to: "/presence", label: "nav.presence", show: can("attendance.record") },
      { to: "/leave", label: "nav.leave", show: ["leave.view", "leave.own", "leave.request", "roster.view"].some(can) },
    ] },
    { id: "reports", navTo: "/reports", label: "nav.reports", icon: "file", tabs: [
      { to: "/reports", label: "nav.tab.allReports", show: can("reports.view") },
      { to: "/summary", label: "nav.summary", show: can("reports.summary") },
      { to: "/schedules", label: "nav.schedules", show: can("schedules.manage") },
      { to: "/due-soon", label: "nav.dueSoon", show: true },
      { to: "/analytics", label: "nav.analytics", show: can("analytics.view") },
    ] },
    { id: "logistics", navTo: "/logistics", label: "nav.logistics", icon: "box", tabs: [
      { to: "/logistics", label: "nav.tab.allStock", show: logisticsAny },
      { to: "/vehicles", go: can("vehicles.view") ? "/vehicles" : "/equipment", label: "nav.vehicles", show: ["vehicles.view", "weapons.view", "equipment.manage"].some(can), match: ["/vehicles", "/vehicle-log", "/vehicle-tracking", "/equipment"] },
      { to: "/weapons", label: "nav.hub.weapons", show: can("weapons.view"), match: ["/weapons", "/inventories", "/holdings"] },
      { to: "/ammunition", go: can("logistics.restricted") ? "/ammunition" : "/accountability", label: "nav.hub.ammunition", show: can("logistics.restricted") || can("weapons.view"), match: ["/ammunition", "/accountability", "/ammo-control"] },
      { to: "/ppe", label: "nav.ppe", show: can("logistics.view") },
      { to: "/food", label: "nav.food", show: can("food.view") },
    ] },
  ];
  const tabMatch = (tab: HubTab) => tab.match ?? [tab.to];
  // one sidebar entry per hub: shown when any tab is, opens the first tab this person may see
  const hubItems: NavItem[] = hubs.map((h) => {
    const visible = h.tabs.filter((tb) => tb.show);
    return { to: h.navTo, icon: h.icon, label: h.label, show: visible.length > 0, go: visible[0] ? (visible[0].go ?? visible[0].to) : undefined, match: h.tabs.flatMap(tabMatch) };
  });
  const hubItem = (id: string) => hubItems[hubs.findIndex((h) => h.id === id)];

  const items: NavItem[] = [
    { to: "/", icon: "grid", label: "nav.dashboard", show: can("dashboard.view") },
    hubItem("units"),
    { to: "/my-record", icon: "idCard", label: "nav.myRecord", show: Boolean(me?.personnel_id) && peopleView },
    hubItem("personnel"),
    hubItem("attendance"),
    { to: "/training", icon: "cap", label: "nav.training", show: ["training.view", "training.configure", "training.report"].some(can) },
    { to: "/ranks", icon: "award", label: "nav.ranks", show: can("ranks.view") },
    { to: "/horin", icon: "layers", label: "nav.horin", show: can("personnel.view") },
    { to: "/payroll", icon: "list", label: "nav.payroll", show: can("payroll.view") },
    { to: "/survivors", icon: "heart", label: "nav.survivors", show: can("survivor.view") },
    hubItem("reports"),
    { to: "/tasks", icon: "checklist", label: "nav.tasks", show: can("tasks.view") },
    hubItem("logistics"),
    { to: "/users", icon: "lock", label: "nav.users", show: can("users.view") },
    { to: "/integrations", icon: "plug", label: "nav.integrations", show: can("integrations.view") },
    { to: "/system-health", icon: "activity", label: "nav.systemHealth", show: can("users.view") },
    { to: "/audit", icon: "check", label: "nav.audit", show: can("audit.view") },
    { to: "/notifications", icon: "bell", label: "nav.notifications", show: true },
  ];

  // the second row of tabs for weapons, ammunition and vehicles (same pages and permission checks as before)
  const subTabDefs: { to: string; label: Key; show: boolean }[] = [
    { to: "/ammunition", label: "nav.ammunition", show: can("logistics.restricted") },
    { to: "/accountability", label: "nav.accountability", show: can("weapons.view") },
    { to: "/ammo-control", label: "nav.ammoControl", show: can("weapons.view") },
    { to: "/weapons", label: "nav.weapons", show: can("weapons.view") },
    { to: "/inventories", label: "nav.inventories", show: can("weapons.view") },
    { to: "/holdings", label: "nav.holdings", show: can("weapons.view") },
    { to: "/vehicles", label: "nav.vehicles", show: can("vehicles.view") },
    { to: "/vehicle-log", label: "vlog.title", show: can("vehicles.view") },
    { to: "/vehicle-tracking", label: "nav.tracking", show: can("vehicles.view") },
    { to: "/equipment", label: "nav.equipment", show: ["vehicles.view", "weapons.view", "equipment.manage"].some(can) },
  ];

  // ---- responsive sidebar: drawer < 768px, persistent sidebar/rail >= 768px ----
  const isMobile = useMedia("(max-width: 767px)");
  const isTablet = useMedia("(max-width: 959px)");
  const [pref, setPref] = useState<"collapsed" | "expanded" | null>(() => {
    try { const v = localStorage.getItem(SIDEBAR_KEY); return v === "collapsed" || v === "expanded" ? v : null; } catch { return null; }
  });
  const collapsed = isTablet || pref === "collapsed"; // below 960px always the icon rail; from 960px the full sidebar unless the user collapsed it
  const [open, setOpen] = useState(false);
  const [folded, setFolded] = useState<string[]>(() => {
    try { const v: unknown = JSON.parse(localStorage.getItem(GROUPS_KEY) ?? "[]"); return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []; } catch { return []; }
  });
  const saveFolded = (next: string[]) => {
    setFolded(next);
    try { localStorage.setItem(GROUPS_KEY, JSON.stringify(next)); } catch { /* preference only */ }
  };
  const drawerOpen = open && isMobile;
  const menuBtn = useRef<HTMLButtonElement>(null);
  const closeBtn = useRef<HTMLButtonElement>(null);
  const sidebar = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<{ text: string; top: number } | null>(null);

  const closeDrawer = useCallback((restoreFocus = false) => {
    setOpen(false);
    if (restoreFocus) menuBtn.current?.focus();
  }, []);
  const toggleCollapsed = () => {
    const next = collapsed ? "expanded" : "collapsed";
    setPref(next);
    setTip(null);
    try { localStorage.setItem(SIDEBAR_KEY, next); } catch { /* preference only */ }
  };

  // close after any navigation (link tap, back/forward) and when the viewport grows past the drawer breakpoint
  useEffect(() => { setOpen(false); }, [location.pathname]);
  useEffect(() => { if (!isMobile) setOpen(false); }, [isMobile]);

  // while the drawer is open: lock background scroll, move focus in, Escape closes, Tab stays inside
  useEffect(() => {
    if (!drawerOpen) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeBtn.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); closeDrawer(true); return; }
      if (e.key !== "Tab" || !sidebar.current) return;
      const f = Array.from(sidebar.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled])")).filter((el) => !el.closest("[hidden]")); // links inside a folded section cannot take focus
      if (f.length === 0) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKey);
    return () => { document.body.style.overflow = prev; document.removeEventListener("keydown", onKey); };
  }, [drawerOpen, closeDrawer]);

  const showTip = (text: string) => (e: { currentTarget: HTMLElement }) => {
    if (!collapsed || isMobile) return;
    const r = e.currentTarget.getBoundingClientRect();
    setTip({ text, top: r.top + r.height / 2 });
  };

  // the icon rail has no room for section headings, so it shows every page with a thin divider between sections
  const rail = collapsed && !isMobile;
  const isHere = (to: string) => (to === "/" ? location.pathname === "/" : location.pathname === to || location.pathname.startsWith(`${to}/`));
  const placed = new Set(NAV_SECTIONS.flatMap((sec) => sec.to));
  const sections = [
    ...NAV_SECTIONS.map((sec) => ({ ...sec, items: sec.to.map((to) => items.find((i) => i.to === to)).filter((i): i is NavItem => !!i && i.show) })),
    // a page added to `items` but not yet to a section still appears, in a heading-less block at the end
    { key: "other", title: undefined, to: [] as string[], items: items.filter((i) => i.show && !placed.has(i.to)) },
  ].filter((sec) => sec.items.length > 0);
  const hereHub = hubs.find((h) => h.tabs.some((tb) => tabMatch(tb).some(isHere)));
  const hubTabs = hereHub ? hereHub.tabs.filter((tb) => tb.show) : [];
  const hereSub = SUB_HUBS.find((h) => h.tabs.some(isHere));
  const subTabs = hereSub ? hereSub.tabs.map((to) => subTabDefs.find((d) => d.to === to)).filter((d): d is (typeof subTabDefs)[number] => !!d && d.show) : [];
  const hereKey = sections.find((sec) => sec.items.some((i) => (i.match ?? [i.to]).some(isHere)))?.key;
  // arriving at a page inside a folded section (a dashboard link, the back button) opens that section
  useEffect(() => {
    if (hereKey && folded.includes(hereKey)) saveFolded(folded.filter((k) => k !== hereKey));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hereKey, location.pathname]);

  // on a narrow screen the open tab may sit past the edge of its row
  useEffect(() => { document.querySelector(".hub-tabs a.active")?.scrollIntoView?.({ block: "nearest", inline: "center" }); }, [location.pathname]);

  // phones: the four things people open most, one thumb away; everything else stays in the menu
  const people = hubItem("personnel");
  const quick: BottomItem[] = [
    { to: "/", icon: "grid", label: "nav.home", show: can("dashboard.view") },
    { to: "/roll-call", icon: "checklist", label: "nav.rollCall", show: can("attendance.record") },
    { to: people.go ?? people.to, icon: people.icon, label: people.label, show: people.show && !can("attendance.record") },
    { icon: "search", label: "common.search", show: searchableModules(can).length > 0, onClick: openSearch },
    { to: "/notifications", icon: "bell", label: "nav.notifications", show: true, badge: count },
  ];

  async function switchLang() {
    const next = lang === "en" ? "so" : "en";
    setLang(next);
    try { await api("/auth/me/", { method: "PATCH", body: { preferred_language: next } }); } catch { /* preference only */ }
  }

  return (
    <div className={`shell${collapsed ? " sb-collapsed" : ""}${isMobile ? " with-bb" : ""}`}>
      <header className="topbar">
        <div className="topbar-start">
          <button ref={menuBtn} type="button" className="icon-btn menu-btn" onClick={() => setOpen(true)}
                  aria-label={t("nav.open")} aria-expanded={drawerOpen} aria-controls="app-sidebar">
            <Icon name="menu" size={20} />
          </button>
          <span className="brand" style={{ display: "inline-flex", alignItems: "center", gap: ".5rem" }}>
            <img src="/puntland-flag.svg" alt="Puntland flag" width={36} height={24} style={{ borderRadius: 3, boxShadow: "0 0 0 1px rgba(198,161,91,.7)" }} />
            <span className="brand-text">{t("app.name")}</span>
          </span>
        </div>
        <GlobalSearch />
        <div className="topbar-actions">
          {!isMobile && <><InstallButton /><ThemeToggle /></>}
          <button onClick={() => void switchLang()} lang={lang === "en" ? "so" : "en"}>{t("lang.other")}</button>
          <Link className="icon-btn" to="/account" aria-label={t("nav.account")} title={t("nav.account")}><Avatar size={28} /></Link>
          {!isMobile && <button className="icon-btn" onClick={() => void logout()} aria-label={t("common.signOut")} title={t("common.signOut")}><Icon name="logout" size={18} /></button>}
        </div>
      </header>
      {import.meta.env.VITE_PREVIEW === "1" && <div className="preview-banner" role="note">{t("preview.banner")}</div>}
      <div className="scope-strip" aria-label={t("scope.label")}>
        {me && me.assignments.length > 0 ? (
          <ul>
            {me.assignments.map((a) => (
              <li key={a.id}>
                <strong>{name(a.role)}</strong>
                <span className="path">
                  <span>{name(a.org_unit)}</span>
                  {a.branch && <span>{name(a.branch)}</span>}
                </span>
                {a.valid_until && <div className="muted">{t("scope.until", { date: a.valid_until })}</div>}
              </li>
            ))}
          </ul>
        ) : (
          <div className="none">{t("users.noAssignments")}</div>
        )}
      </div>
      {drawerOpen && <button type="button" className="sidebar-backdrop" tabIndex={-1} aria-hidden="true" onClick={() => closeDrawer()} />}
      <div id="app-sidebar" ref={sidebar} className={`sidebar${drawerOpen ? " open" : ""}`}
           role={drawerOpen ? "dialog" : undefined} aria-modal={drawerOpen ? true : undefined} aria-label={drawerOpen ? t("nav.label") : undefined}>
        <div className="nav-head">
          <span className="nav-brand">
            <img src="/puntland-flag.svg" alt="" width={36} height={24} style={{ borderRadius: 3, boxShadow: "0 0 0 1px rgba(198,161,91,.7)" }} />
            {t("app.name")}
          </span>
          <button ref={closeBtn} type="button" className="icon-btn nav-close" onClick={() => closeDrawer(true)} aria-label={t("nav.close")}>
            <Icon name="close" size={20} />
          </button>
          <button type="button" className="icon-btn nav-toggle" onClick={toggleCollapsed} aria-expanded={!collapsed}
                  aria-controls="app-nav" aria-label={collapsed ? t("nav.expand") : t("nav.collapse")}
                  onMouseEnter={showTip(collapsed ? t("nav.expand") : t("nav.collapse"))} onMouseLeave={() => setTip(null)}
                  onFocus={showTip(collapsed ? t("nav.expand") : t("nav.collapse"))} onBlur={() => setTip(null)}>
            <Icon name={collapsed ? "chevronsRight" : "chevronsLeft"} size={18} />
          </button>
        </div>
        <nav id="app-nav" className="nav" aria-label={t("nav.label")}>
          {sections.map((sec) => {
            const isOpen = rail || !sec.title || !folded.includes(sec.key);
            return (
              <div className="nav-group" key={sec.key}>
                {sec.title && !rail && (
                  <button type="button" className="nav-group-head" aria-expanded={isOpen} aria-controls={`nav-g-${sec.key}`}
                          onClick={() => saveFolded(isOpen ? [...folded, sec.key] : folded.filter((k) => k !== sec.key))}>
                    <span>{t(sec.title)}</span>
                    <Icon name="arrow" size={14} />
                  </button>
                )}
                <div id={`nav-g-${sec.key}`} hidden={!isOpen}>
                  {sec.items.map((i) => {
                    const label = `${t(i.label)}${i.to === "/notifications" && count > 0 ? ` (${count})` : ""}`;
                    return (
                      <NavLink key={i.to} to={i.go ?? i.to} end={i.to === "/"} className={() => ((i.match ?? [i.to]).some(isHere) ? "active" : "")}
                               data-unread={i.to === "/notifications" && count > 0 ? "" : undefined}
                               onClick={() => setOpen(false)}
                               onMouseEnter={showTip(label)} onMouseLeave={() => setTip(null)} onFocus={showTip(label)} onBlur={() => setTip(null)}>
                        <Icon name={i.icon} size={20} />
                        <span className="nav-label">{label}</span>
                      </NavLink>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </nav>
        {isMobile && (
          <div className="nav-foot">
            <ThemeToggle />
            <InstallButton />
            <button type="button" className="nav-signout" onClick={() => void logout()}><Icon name="logout" size={18} /><span>{t("common.signOut")}</span></button>
          </div>
        )}
      </div>
      {tip && <div className="nav-tip" role="presentation" style={{ top: tip.top }}>{tip.text}</div>}
      <main>
        <CrumbProvider>
        <Breadcrumbs />
        {hereHub && hubTabs.length > 1 && (
          <nav className="tabs hub-tabs" aria-label={t(hereHub.label)}>
            {hubTabs.map((tb) => {
              const here = tabMatch(tb).some(isHere);
              return (
                <NavLink key={tb.to} to={tb.go ?? tb.to} className={() => `tab${here ? " active" : ""}`} aria-current={here ? "page" : undefined}>
                  {t(tb.label)}
                </NavLink>
              );
            })}
          </nav>
        )}
        {hereSub && subTabs.length > 1 && (
          <nav className="tabs sub-tabs" aria-label={t(hereSub.label)}>
            {subTabs.map((i) => (
              <NavLink key={i.to} to={i.to} className={() => `tab${isHere(i.to) ? " active" : ""}`} aria-current={isHere(i.to) ? "page" : undefined}>
                {t(i.label)}
              </NavLink>
            ))}
          </nav>
        )}
        <PasswordPrompt />
        <MfaPrompt />
        <PageBoundary path={location.pathname}>
          <Suspense fallback={<Loading />}><Outlet /></Suspense>
        </PageBoundary>
        </CrumbProvider>
      </main>
      <footer className="muted small" style={{ textAlign: "center", padding: "1rem" }}>{t("app.name")} · {t("app.footer")}</footer>
      {isMobile && <BottomBar items={quick} isHere={isHere} />}
      <StepUpDialog />
    </div>
  );
}
