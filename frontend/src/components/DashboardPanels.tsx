import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import type { AuditEvent, Dashboard as Data, NotificationItem, Page, RegionHeadcount, SubmissionRow, UnitTaskOut } from "../api/types";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";
import { timeAgo } from "../lib/time";
import { Icon, type IconName } from "./Icon";
import { ChartPanel, RegionChart } from "./DashboardCharts";
import { Chip, TabPanel, Tabs } from "./ui";
import { statusTone } from "./status";

function Head({ icon, title, id, to, link, tone = "" }: { icon: IconName; title: string; id: string; to?: string; link?: string; tone?: string }) {
  return (
    <header><span className={`ico ${tone}`}><Icon name={icon} size={18} /></span><h2 id={id}>{title}</h2>{to && link ? <Link className="panel-link" to={to}>{link}</Link> : null}</header>
  );
}

/** Reports waiting for this person's review, oldest-first as the server returns them; each opens the existing report page. */
export function ReviewQueuePanel({ count }: { count: number }) {
  const { t, name } = useI18n();
  const list = useFetch<Page<SubmissionRow>>(count > 0 ? "/reports/submissions/" : null, { awaiting_review: 1, page_size: 5 });
  const rows = list.data?.results ?? [];
  return (
    <section className="panel" aria-labelledby="dash-review">
      <Head icon="file" tone={count > 0 ? "warn" : "ok"} id="dash-review" title={t("dash.reviewQueue")} to="/reports" link={t("dash.viewAll")} />
      <p className="panel-figure"><b className={count > 0 ? "warn" : "zero"}>{count.toLocaleString()}</b></p>
      {count === 0 ? <p className="muted" role="status">{t("dash.reviewNone")}</p> : rows.length === 0 ? <div className="skeleton-line" role="status" aria-label={t("common.loading")} /> : (
        <ul className="mini-list">
          {rows.map((s) => (
            <li key={s.id}><Link to={`/reports/${s.id}`}><b>{s.title || name(s.report_type)}</b></Link>
              <span className="muted">{name(s.org_unit)} · {s.period_start}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** Open and in-progress unit tasks, overdue first. The counts are over the tasks the server returns for this user. */
export function TasksPanel() {
  const { t } = useI18n();
  const list = useFetch<{ results: UnitTaskOut[] }>("/operations/tasks/");
  if (list.error) return null;
  const open = (list.data?.results ?? []).filter((x) => x.status === "open" || x.status === "in_progress");
  const overdue = open.filter((x) => x.overdue).length;
  const next = [...open].sort((a, b) => Number(b.overdue) - Number(a.overdue) || (a.due_on ?? "9999").localeCompare(b.due_on ?? "9999")).slice(0, 4);
  return (
    <section className="panel" aria-labelledby="dash-tasks">
      <Head icon="check" tone={overdue > 0 ? "bad" : open.length > 0 ? "warn" : "ok"} id="dash-tasks" title={t("dash.tasksOutstanding")} to="/tasks" link={t("dash.viewAll")} />
      <p className="panel-figure"><b className={open.length > 0 ? "" : "zero"}>{open.length.toLocaleString()}</b>
        {overdue > 0 && <Chip tone="bad">{t("dash.tasksOverdue", { n: overdue })}</Chip>}</p>
      {list.loading && !list.data ? <div className="skeleton-line" role="status" aria-label={t("common.loading")} /> : next.length === 0 ? <p className="muted" role="status">{t("dash.tasksNone")}</p> : (
        <ul className="mini-list">
          {next.map((x) => (
            <li key={x.id}><Link to="/tasks"><b>{x.title}</b></Link>
              <span className="muted">{x.org_unit_name}{x.due_on ? ` · ${t("dash.tasksDue", { date: x.due_on })}` : ""}</span></li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** How much of the enrolled workload has started. Figures come from the dashboard payload. */
export function TrainingPanel({ training }: { training: NonNullable<Data["training"]> }) {
  const { t } = useI18n();
  const all = training.in_progress + training.enrolled;
  const share = all > 0 ? Math.round((training.in_progress / all) * 100) : 0;
  return (
    <section className="panel" aria-labelledby="dash-training">
      <Head icon="cap" id="dash-training" title={t("dash.trainingProgress")} to="/training" link={t("dash.viewAll")} />
      {all === 0 ? <p className="muted" role="status">{t("dash.trainingNone")}</p> : (
        <>
          <p className="panel-figure"><b>{training.in_progress.toLocaleString()}</b><span className="muted">{t("dash.inProgress")}</span></p>
          <div className="meter" role="img" aria-label={t("dash.trainingShare", { n: share })}><span style={{ width: `${share}%` }} /></div>
          <div className="prow"><span>{t("dash.inProgress")}</span><b>{training.in_progress.toLocaleString()}</b></div>
          <div className="prow"><span>{t("dash.enrolled")}</span><b>{training.enrolled.toLocaleString()}</b></div>
          <p className="muted">{t("dash.trainingShare", { n: share })}</p>
        </>
      )}
    </section>
  );
}

function Tile({ tone, icon, label, value, note, to, go }: { tone: "ok" | "warn" | "bad"; icon: IconName; label: string; value: string; note: string; to: string; go: string }) {
  return (
    <Link to={to} className={`health-tile ${tone}`} aria-label={`${label}: ${value}. ${note}. ${go}`}>
      <span className="ico"><Icon name={icon} size={18} /></span>
      <span className="health-label">{label}</span>
      <span className="health-value">{value}</span>
      <span className="health-note">{note}</span>
    </Link>
  );
}

type T = ReturnType<typeof useI18n>["t"];

/** MFA compliance, account status, denied requests and failed sign-ins as tiles; red means someone should act now. */
function securityTiles(t: T, accounts?: Data["accounts"], audit?: Data["audit"], withVolume = false): { tiles: ReactNode[]; worst: boolean } {
  const tiles: ReactNode[] = [];
  let worst = false;
  const filterTo = (outcome: string, action?: string) => `/audit?outcome=${outcome}${action ? `&action=${encodeURIComponent(action)}` : ""}`;
  if (audit && withVolume) {
    tiles.push(<Tile key="e24" tone="ok" icon="clock" label={t("dash.auditTitle")} value={audit.events_24h.toLocaleString()} note={t("dash.events")} to="/audit" go={t("dash.openAuditLog")} />);
    if (audit.daily) {
      const total = audit.daily.reduce((n, d) => n + d.events, 0);
      const issues = audit.daily.reduce((n, d) => n + d.issues, 0);
      tiles.push(<Tile key="e7" tone={issues > 0 ? "warn" : "ok"} icon="activity" label={t("dash.events7d")} value={total.toLocaleString()}
        note={`${t("dash.activityIssues")}: ${issues.toLocaleString()}`} to="/audit" go={t("dash.openAuditLog")} />);
    }
  }
  if (accounts) {
    const gap = accounts.privileged_without_mfa;
    if (gap > 0) worst = true;
    tiles.push(<Tile key="mfa" tone={gap > 0 ? "bad" : "ok"} icon="lock" label={t("dash.mfaCompliance")} value={gap > 0 ? gap.toLocaleString() : t("dash.healthy")}
      note={gap > 0 ? t("dash.mfaGap", { n: gap }) : t("dash.mfaOk")} to="/users" go={t("dash.openUsers")} />);
    tiles.push(<Tile key="acc" tone="ok" icon="users" label={t("dash.accountStatus")} value={accounts.active.toLocaleString()}
      note={t("dash.accountsSplit", { active: accounts.active.toLocaleString(), disabled: accounts.disabled.toLocaleString() })} to="/users" go={t("dash.openUsers")} />);
  }
  if (audit) {
    if (audit.failed_logins_24h > 0) worst = true;
    tiles.push(<Tile key="den" tone={audit.denied_24h > 0 ? "warn" : "ok"} icon="alert" label={t("dash.deniedRequests")} value={audit.denied_24h.toLocaleString()}
      note={audit.denied_24h > 0 ? t("dash.needsAttention") : t("dash.healthy")} to={filterTo("denied")} go={t("dash.openAuditLog")} />);
    tiles.push(<Tile key="fail" tone={audit.failed_logins_24h > 0 ? "bad" : "ok"} icon="activity" label={t("dash.failedSignins")} value={audit.failed_logins_24h.toLocaleString()}
      note={audit.failed_logins_24h > 0 ? t("dash.needsAttention") : t("dash.healthy")} to={filterTo("failure", "auth.login")} go={t("dash.openAuditLog")} />);
  }
  return { tiles, worst };
}

/** Kept for any page that still wants the four plain tiles; the dashboard itself uses SecurityAuditPanel. */
export function SecurityPanel({ accounts, audit }: { accounts?: Data["accounts"]; audit?: Data["audit"] }) {
  const { t } = useI18n();
  const { can } = useAuth();
  if (!accounts && !audit) return null;
  const { tiles, worst } = securityTiles(t, accounts, audit);
  return (
    <section className={`panel health${worst ? " has-bad" : ""}`} aria-labelledby="dash-health">
      <header><span className={`ico ${worst ? "bad" : "ok"}`}><Icon name={worst ? "alert" : "check"} size={18} /></span><h2 id="dash-health">{t("dash.sinceYesterday")}</h2>
        {can("audit.view") && <Link className="panel-link" to="/audit">{t("dash.openAuditLog")}</Link>}</header>
      <div className="health-grid">{tiles}</div>
    </section>
  );
}

/** The most recent failed or denied audit events as a bare list, for people who may read the audit log. */
export function ExceptionsList() {
  const { t, lang } = useI18n();
  const failed = useFetch<Page<AuditEvent>>("/audit-events/", { outcome: "failure", page_size: 5 });
  const denied = useFetch<Page<AuditEvent>>("/audit-events/", { outcome: "denied", page_size: 5 });
  if (failed.error && denied.error) return null;
  const rows = [...(failed.data?.results ?? []), ...(denied.data?.results ?? [])]
    .sort((a, b) => b.occurred_at.localeCompare(a.occurred_at)).slice(0, 6);
  const loading = (failed.loading && !failed.data) || (denied.loading && !denied.data);
  if (loading) return <div className="skeleton-line" role="status" aria-label={t("common.loading")} />;
  if (rows.length === 0) return <p className="muted" role="status">{t("dash.exceptionsNone")}</p>;
  return (
    <ul className="activity">
      {rows.map((e) => (
        <li key={e.id}>
          <span className="ico"><Icon name="alert" size={16} /></span>
          <div className="activity-main"><b>{e.action}</b><span className="muted">{[e.actor_username || "-", e.entity_type].filter(Boolean).join(" · ")}</span></div>
          <Chip tone={statusTone(e.outcome)}>{e.outcome}</Chip>
          <time className="activity-time" dateTime={e.occurred_at}>{timeAgo(e.occurred_at, lang)}</time>
        </li>
      ))}
    </ul>
  );
}

export function ExceptionsPanel() {
  const { t } = useI18n();
  return (
    <section className="panel chart-panel" aria-labelledby="dash-exc">
      <Head icon="alert" id="dash-exc" title={t("dash.exceptions")} to="/audit?outcome=failure" link={t("dash.viewAll")} />
      <ExceptionsList />
    </section>
  );
}

/** Latest audit events for people who may read the audit log, otherwise the person's own notifications. */
export function RecentActivityList() {
  const { t, tr, lang } = useI18n();
  const { can } = useAuth();
  const audit = can("audit.view");
  const events = useFetch<Page<AuditEvent>>(audit ? "/audit-events/" : null, { page_size: 6 });
  const notes = useFetch<Page<NotificationItem>>(audit ? null : "/notifications/", { page_size: 6 });
  const rows: { id: string; icon: IconName; title: string; sub: string; at: string; chip?: { tone: string; text: string } }[] = audit
    ? (events.data?.results ?? []).map((e) => ({ id: e.id, icon: "activity", title: e.action, sub: [e.actor_username || "-", e.entity_type].filter(Boolean).join(" · "), at: e.occurred_at,
        chip: { tone: statusTone(e.outcome), text: e.outcome } }))
    : (notes.data?.results ?? []).map((n) => ({ id: n.id, icon: "bell", title: tr(`nkind.${n.kind}`) ?? n.kind, sub: n.submission?.title ?? t("note.noAccess"), at: n.created_at }));
  const src = audit ? events : notes;
  if (src.error) return null;
  if (src.loading && !src.data) return <div className="skeleton-line" role="status" aria-label={t("common.loading")} />;
  if (rows.length === 0) return <p className="muted">{t("dash.recentNone")}</p>;
  return (
    <ul className="activity">
      {rows.map((r) => (
        <li key={r.id}>
          <span className="ico"><Icon name={r.icon} size={16} /></span>
          <div className="activity-main"><b>{r.title}</b><span className="muted">{r.sub}</span></div>
          {r.chip ? <Chip tone={r.chip.tone}>{r.chip.text}</Chip> : null}
          <time className="activity-time" dateTime={r.at}>{timeAgo(r.at, lang)}</time>
        </li>
      ))}
    </ul>
  );
}

/** The recent-activity list as its own card, for people who have no security figures to show it beside. */
export function RecentActivityPanel() {
  const { t } = useI18n();
  const { can } = useAuth();
  return (
    <section className="panel" aria-labelledby="dash-recent">
      <Head icon="clock" id="dash-recent" title={t("dash.recent")} to={can("audit.view") ? "/audit" : "/notifications"} link={t("dash.viewAll")} />
      <RecentActivityList />
    </section>
  );
}

type AuditView = "recent" | "exceptions";

/**
 * One card for everything about security and audit: 24 hour and 7 day volume, MFA and account status, failed and denied counts,
 * the activity chart, and a switch between recent activity and audit exceptions. Every tile still links to the same page as before.
 */
export function SecurityAuditPanel({ accounts, audit, chart }: { accounts?: Data["accounts"]; audit?: Data["audit"]; chart?: ReactNode }) {
  const { t } = useI18n();
  const { can } = useAuth();
  const [view, setView] = useState<AuditView>("recent");
  if (!accounts && !audit) return null;
  const canAudit = can("audit.view");
  const { tiles, worst } = securityTiles(t, accounts, audit, true);
  return (
    <section className={`panel health sec-card${worst ? " has-bad" : ""}`} aria-labelledby="dash-sec">
      <header><span className={`ico ${worst ? "bad" : "ok"}`}><Icon name={worst ? "alert" : "check"} size={18} /></span><h2 id="dash-sec">{t("dash.securityAudit")}</h2>
        {canAudit && <Link className="panel-link" to="/audit">{t("dash.openAuditLog")}</Link>}</header>
      <div className="health-grid compact">{tiles}</div>
      <div className={`sec-split${chart ? "" : " single"}`}>
        {chart ? <div className="sec-chart">{chart}</div> : null}
        <div className="sec-feed">
          {canAudit ? (
            <>
              <Tabs<AuditView> tabs={[{ id: "recent", label: t("dash.recent") }, { id: "exceptions", label: t("dash.exceptions") }]}
                value={view} onChange={setView} label={t("dash.auditView")} controls idPrefix="dash-audit" />
              <TabPanel id="recent" idPrefix="dash-audit" active={view === "recent"}><RecentActivityList /></TabPanel>
              <TabPanel id="exceptions" idPrefix="dash-audit" active={view === "exceptions"}><ExceptionsList /></TabPanel>
            </>
          ) : <RecentActivityList />}
        </div>
      </div>
    </section>
  );
}

function WorkRow({ to, icon, tone, label, sub, count, chip, children }:
  { to: string; icon: IconName; tone: "ok" | "warn" | "bad"; label: string; sub?: string; count: number; chip?: ReactNode; children?: ReactNode }) {
  const zero = count === 0;
  return (
    <div className={`work-row${zero ? " zero" : ""}`}>
      <Link to={to} className="work-main">
        <span className={`ico ${zero ? "" : tone}`}><Icon name={icon} size={16} /></span>
        <span className="work-label">{label}{sub ? <span className="muted work-sub">{sub}</span> : null}</span>
        {chip}
        <b className={`work-count${zero ? " zero" : ` ${tone}`}`}>{count.toLocaleString()}</b>
        <Icon name="arrow" size={16} />
      </Link>
      {!zero && children}
    </div>
  );
}

/**
 * Pending approvals, reports awaiting review and outstanding tasks in one card. Counts come from the same data as the three cards it replaces;
 * a row with nothing in it shrinks to one muted line.
 */
export function ActionWorkloadPanel({ reviewCount, draftRanks, hasApprovalSource, showTasks, allClear }:
  { reviewCount?: number; draftRanks: number; hasApprovalSource: boolean; showTasks: boolean; allClear: boolean }) {
  const { t, name } = useI18n();
  const queue = useFetch<Page<SubmissionRow>>(reviewCount !== undefined && reviewCount > 0 ? "/reports/submissions/" : null, { awaiting_review: 1, page_size: 3 });
  const taskList = useFetch<{ results: UnitTaskOut[] }>(showTasks ? "/operations/tasks/" : null);
  const tasksOk = showTasks && !taskList.error && !(taskList.loading && !taskList.data);
  const open = (taskList.data?.results ?? []).filter((x) => x.status === "open" || x.status === "in_progress");
  const overdue = open.filter((x) => x.overdue).length;
  const next = [...open].sort((a, b) => Number(b.overdue) - Number(a.overdue) || (a.due_on ?? "9999").localeCompare(b.due_on ?? "9999")).slice(0, 3);
  const review = reviewCount ?? 0;
  const approvalTotal = review + draftRanks;
  // when ranks add nothing, the approvals figure is the review queue itself, so only the queue row is drawn
  const showApprovals = hasApprovalSource && (draftRanks > 0 || reviewCount === undefined);
  const needAction = approvalTotal + open.length;
  const rowsZero = (!showApprovals || approvalTotal === 0) && review === 0 && (!tasksOk || open.length === 0);
  return (
    <section className="panel work-card" aria-labelledby="dash-work">
      <header>
        <span className={`ico ${needAction > 0 ? (overdue > 0 ? "bad" : "warn") : "ok"}`}><Icon name={needAction > 0 ? "clock" : "check"} size={18} /></span>
        <h2 id="dash-work">{t("dash.actionWorkload")}</h2>
        {needAction > 0 ? <Chip tone={overdue > 0 ? "bad" : "warn"}>{t("dash.actionTotal", { n: needAction })}</Chip> : null}
      </header>
      {showApprovals && (
        <WorkRow to={review > 0 ? "/reports" : "/ranks"} icon="clock" tone="warn" label={t("dash.pending")} count={approvalTotal}
          sub={reviewCount !== undefined && draftRanks > 0 ? t("dash.pendingSplit", { reports: review, ranks: draftRanks }) : undefined} />
      )}
      {reviewCount !== undefined && (
        <WorkRow to="/reports" icon="file" tone="warn" label={t("dash.reviewQueue")} count={review}>
          {queue.loading && !queue.data ? <div className="skeleton-line" role="status" aria-label={t("common.loading")} /> : (
            <ul className="mini-list">
              {(queue.data?.results ?? []).map((s) => (
                <li key={s.id}><Link to={`/reports/${s.id}`}><b>{s.title || name(s.report_type)}</b></Link>
                  <span className="muted">{name(s.org_unit)} · {s.period_start}</span></li>
              ))}
            </ul>
          )}
        </WorkRow>
      )}
      {tasksOk && (
        <WorkRow to="/tasks" icon="check" tone={overdue > 0 ? "bad" : "warn"} label={t("dash.tasksOutstanding")} count={open.length}
          chip={overdue > 0 ? <Chip tone="bad">{t("dash.tasksOverdue", { n: overdue })}</Chip> : undefined}>
          <ul className="mini-list">
            {next.map((x) => (
              <li key={x.id}><Link to="/tasks"><b>{x.title}</b></Link>
                <span className="muted">{x.org_unit_name}{x.due_on ? ` · ${t("dash.tasksDue", { date: x.due_on })}` : ""}</span></li>
            ))}
          </ul>
        </WorkRow>
      )}
      {rowsZero && allClear ? (
        <p className="work-clear muted" role="status"><Icon name="check" size={16} /><span><b>{t("dash.allClear")}</b> {t("dash.allClearHint")}</span></p>
      ) : null}
    </section>
  );
}

/** Personnel by region, with scope and rank-catalogue figures folded in as one line of facts instead of separate cards. Zero figures are left out. */
export function PersonnelScopePanel({ personnel, scope, ranks, linkFor }: {
  personnel?: Data["personnel"]; scope?: Data["scope"]; ranks?: Data["ranks"];
  linkFor?: (row: RegionHeadcount) => { all: string; active: string } | null;
}) {
  const { t } = useI18n();
  if (!personnel && !scope && !ranks) return null;
  const hasRegions = !!personnel?.by_region;
  const stat = (key: string, label: string, value: number, extra?: { to?: string; warn?: boolean }) => (value > 0
    ? <span key={key} className={extra?.warn ? "warnstat" : ""}>{extra?.to ? <Link to={extra.to}><b>{value.toLocaleString()}</b> {label}</Link> : <><b>{value.toLocaleString()}</b> {label}</>}</span>
    : null);
  const facts = [
    // the region chart already states total, active and inactive; only draw them here when there is no chart
    ...(personnel && !hasRegions ? [stat("tot", t("dash.personnelTitle"), personnel.total), stat("act", t("dash.activePersonnel"), personnel.active),
      stat("ina", t("dash.inactive"), personnel.total - personnel.active, { warn: true })] : []),
    ...(scope ? [stat("u", t("dash.units"), scope.units_in_scope), stat("r", t("dash.regions"), scope.regions_in_scope), stat("b", t("dash.branchCommands"), scope.branch_commands_in_scope)] : []),
    ...(ranks ? [stat("rd", `${t("dash.ranksTitle")}: ${t("dash.draft")}`, ranks.draft, { to: "/ranks", warn: true }), stat("ra", `${t("dash.ranksTitle")}: ${t("dash.approved")}`, ranks.approved)] : []),
  ].filter(Boolean);
  return (
    <ChartPanel icon="map" title={hasRegions ? t("dash.personnelScope") : t("dash.personnelTitle")}>
      {hasRegions && personnel?.by_region ? <RegionChart rows={personnel.by_region} linkFor={linkFor} /> : null}
      {facts.length > 0 && <div className="chart-stats scope-facts">{facts}</div>}
    </ChartPanel>
  );
}
