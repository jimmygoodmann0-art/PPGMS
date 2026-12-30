import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Course, Page, PersonBrief, TrainingRec, TrainingSummary } from "../api/types";
import { useFetch } from "../api/useFetch";
import { useAuth } from "../auth/AuthContext";
import { DataTable, type Column } from "../components/DataTable";
import { FilterBar } from "../components/FilterBar";
import { statusTone } from "../components/status";
import { Chip, ErrorNotice, Field, Loading, Tabs } from "../components/ui";
import { useI18n, type Key } from "../i18n";

type Tab = "records" | "courses" | "summary";
const STATUSES = ["enrolled", "in_progress", "completed", "failed", "withdrawn"];
const today = () => new Date().toISOString().slice(0, 10);

function Enrol({ courses, onDone }: { courses: Course[]; onDone: (id: string) => void }) {
  const { t, name } = useI18n();
  const [q, setQ] = useState("");
  const people = useFetch<Page<PersonBrief>>(q.trim().length >= 2 ? "/training/people/" : null, { q });
  const [person, setPerson] = useState("");
  const [course, setCourse] = useState("");
  const [start, setStart] = useState(today());
  const [end, setEnd] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<unknown>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const r = await api<TrainingRec>("/training/records/", { method: "POST", body: {
        personnel: person, course, start_date: start, end_date: end || null, notes } });
      onDone(r.id);
    } catch (err) { setError(err); }
  }
  return (
    <form className="card" onSubmit={(e) => void save(e)}>
      <h2>{t("tr.enrol")}</h2>
      <ErrorNotice error={error} />
      <Field label={t("tr.searchPerson")}><input value={q} onChange={(e) => { setQ(e.target.value); setPerson(""); }} /></Field>
      {people.data && (
        <Field label={t("tr.person")}>
          <select value={person} onChange={(e) => setPerson(e.target.value)} required>
            <option value="" />
            {people.data.results.map((p) => <option key={p.id} value={p.id}>{p.full_name} ({name(p.org_unit)})</option>)}
          </select>
        </Field>
      )}
      <Field label={t("tr.course")}>
        <select value={course} onChange={(e) => setCourse(e.target.value)} required>
          <option value="" />{courses.filter((c) => c.active).map((c) => <option key={c.id} value={c.id}>{name(c)}</option>)}
        </select>
      </Field>
      <div className="grid">
        <Field label={t("tr.start")}><input type="date" value={start} onChange={(e) => setStart(e.target.value)} required /></Field>
        <Field label={t("tr.end")}><input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></Field>
      </div>
      <Field label={t("tr.notes")}><input value={notes} maxLength={300} onChange={(e) => setNotes(e.target.value)} /></Field>
      <button type="submit" disabled={!person}>{t("common.create")}</button>
    </form>
  );
}

function RecordsTab() {
  const { t, name } = useI18n();
  const { can } = useAuth();
  const navigate = useNavigate();
  const [status, setStatus] = useState("");
  const [course, setCourse] = useState("");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const courses = useFetch<Course[]>("/training/courses/");
  const list = useFetch<Page<TrainingRec>>("/training/records/", { status, course, page });

  const columns: Column<TrainingRec>[] = [
    { id: "person", header: t("tr.person"), width: 230, locked: true, sort: (r) => r.personnel.full_name, cell: (r) => <Link to={`/training/records/${r.id}`}>{r.personnel.full_name}</Link> },
    { id: "course", header: t("tr.course"), width: 220, sort: (r) => name(r.course), cell: (r) => name(r.course) },
    { id: "unit", header: t("pers.unit"), width: 200, sort: (r) => name(r.personnel.org_unit), cell: (r) => name(r.personnel.org_unit) },
    { id: "status", header: t("tr.status"), width: 140, sort: (r) => r.status, cell: (r) => <Chip tone={statusTone(r.status)}>{t(`tstatus.${r.status}` as Key)}</Chip> },
    { id: "start", header: t("tr.start"), width: 130, sort: (r) => r.start_date, cell: (r) => r.start_date },
    { id: "end", header: t("tr.end"), width: 130, hidden: true, sort: (r) => r.end_date, cell: (r) => r.end_date ?? "-" },
    { id: "done", header: t("tr.completedOn"), width: 140, hidden: true, sort: (r) => r.completed_on, cell: (r) => r.completed_on ?? "-" },
  ];
  const resetAll = () => { setStatus(""); setCourse(""); setPage(1); };

  return (
    <>
      <FilterBar
        filters={[
          { id: "status", label: t("tr.status"), value: status, onChange: (v) => { setStatus(v); setPage(1); }, options: STATUSES.map((s) => ({ value: s, label: t(`tstatus.${s}` as Key) })) },
          { id: "course", label: t("tr.course"), value: course, onChange: (v) => { setCourse(v); setPage(1); }, options: (courses.data ?? []).map((c) => ({ value: c.id, label: name(c) })) },
        ]}
        onReset={resetAll} />
      {can("training.manage") && !adding && <button className="mb-075" onClick={() => setAdding(true)}>{t("tr.enrol")}</button>}
      {adding && <Enrol courses={courses.data ?? []} onDone={(id) => navigate(`/training/records/${id}`)} />}
      <ErrorNotice error={list.error} />
      <DataTable id="training-records" caption={t("tr.title")} columns={columns} rows={list.data?.results} rowKey={(r) => r.id} loading={list.loading}
                 filtered={!!(status || course)} onReset={resetAll} empty={{ icon: "cap", title: t("tr.noRecords") }}
                 page={page} count={list.data?.count} pageSize={25} onPage={setPage} />
    </>
  );
}

function CoursesTab() {
  const { t, name } = useI18n();
  const { can } = useAuth();
  const list = useFetch<Course[]>("/training/courses/");
  const [adding, setAdding] = useState(false);
  const [f, setF] = useState({ code: "", name_en: "", name_so: "", duration_days: "" });
  const columns: Column<Course>[] = [
    { id: "name", header: t("tr.course"), width: 260, locked: true, sort: (c) => name(c), cell: (c) => name(c) },
    { id: "code", header: t("tr.code"), width: 180, sort: (c) => c.code, cell: (c) => c.code },
    { id: "days", header: t("tr.duration"), width: 140, align: "right", sort: (c) => c.duration_days, cell: (c) => c.duration_days ?? "-" },
    { id: "state", header: t("tr.status"), width: 130, sort: (c) => (c.active ? 0 : 1), cell: (c) => <Chip tone={c.active ? "ok" : "neutral"}>{t(c.active ? "common.active" : "common.inactive")}</Chip> },
  ];
  const [error, setError] = useState<unknown>(null);

  async function add(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api("/training/courses/", { method: "POST", body: { ...f, duration_days: f.duration_days ? Number(f.duration_days) : null } });
      setAdding(false);
      list.reload();
    } catch (err) { setError(err); }
  }
  return (
    <>
      {can("training.configure") && !adding && <button className="mb-075" onClick={() => setAdding(true)}>{t("tr.addCourse")}</button>}
      {adding && (
        <form className="card" onSubmit={(e) => void add(e)}>
          <ErrorNotice error={error} />
          <Field label={t("tr.code")}><input value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} required /></Field>
          <Field label={t("org.nameEn")}><input value={f.name_en} onChange={(e) => setF({ ...f, name_en: e.target.value })} required /></Field>
          <Field label={t("org.nameSo")}><input value={f.name_so} onChange={(e) => setF({ ...f, name_so: e.target.value })} /></Field>
          <Field label={t("tr.duration")}><input type="number" min={1} value={f.duration_days} onChange={(e) => setF({ ...f, duration_days: e.target.value })} /></Field>
          <div className="row">
            <button type="submit">{t("common.create")}</button>
            <button type="button" className="secondary" onClick={() => setAdding(false)}>{t("common.cancel")}</button>
          </div>
        </form>
      )}
      <ErrorNotice error={list.error} />
      <DataTable id="training-courses" caption={t("tr.tab.courses")} columns={columns} rows={list.data} rowKey={(c) => c.id} loading={list.loading}
                 clientPageSize={25} empty={{ icon: "cap", title: t("common.empty") }} />
    </>
  );
}

function SummaryTab() {
  const { t, name } = useI18n();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const data = useFetch<TrainingSummary>("/training/summary/", { from, to });
  type Row = TrainingSummary["rows"][number];
  const columns: Column<Row>[] = [
    { id: "course", header: t("tr.course"), width: 220, locked: true, sort: (r) => name(r.course), cell: (r) => name(r.course) },
    { id: "region", header: t("sum.region"), width: 180, sort: (r) => name(r.region), cell: (r) => name(r.region) },
    ...STATUSES.map((s): Column<Row> => ({ id: s, header: t(`tstatus.${s}` as Key), width: 120, align: "right", sort: (r) => r.counts[s] ?? 0, cell: (r) => r.counts[s] ?? 0 })),
    { id: "total", header: t("dash.total"), width: 100, align: "right", sort: (r) => r.total, cell: (r) => <b>{r.total}</b> },
  ];
  return (
    <>
      <div className="grid">
        <Field label={t("sum.from")}><input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label={t("sum.to")}><input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></Field>
      </div>
      <ErrorNotice error={data.error} />
      <DataTable id="training-summary" caption={t("tr.tab.summary")} columns={columns} rows={data.data?.rows} rowKey={(r) => `${r.course.id}-${r.region.id}`}
                 loading={data.loading} clientPageSize={25} empty={{ icon: "cap", title: t("sum.empty") }} />
    </>
  );
}

export function TrainingHome() {
  const { t } = useI18n();
  const { can } = useAuth();
  const all: [Tab, Key, boolean][] = [
    ["records", "tr.tab.records", can("training.view")],
    ["courses", "tr.tab.courses", can("training.view") || can("training.configure")],
    ["summary", "tr.tab.summary", can("training.report")],
  ];
  const tabs = all.filter(([, , show]) => show).map(([id, label]) => ({ id, label: t(label) }));
  const [tab, setTab] = useState<Tab>(tabs[0]?.id ?? "courses");
  return (
    <>
      <h1>{t("tr.title")}</h1>
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {tab === "records" && <RecordsTab />}
      {tab === "courses" && <CoursesTab />}
      {tab === "summary" && <SummaryTab />}
    </>
  );
}

export function TrainingRecordDetail() {
  const { id = "" } = useParams();
  const { t, name } = useI18n();
  const { can } = useAuth();
  const rec = useFetch<TrainingRec>(`/training/records/${id}/`);
  const [completedOn, setCompletedOn] = useState(today());
  const [notes, setNotes] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const r = rec.data;
  const open = r && (r.status === "enrolled" || r.status === "in_progress");

  async function setStatus(status: string) {
    if (!r) return;
    setError(null);
    try {
      await api(`/training/records/${r.id}/status/`, { method: "POST", body: {
        status, version: r.version, completed_on: status === "completed" ? completedOn : undefined } });
      rec.reload();
    } catch (err) { setError(err); }
  }
  async function saveNotes(e: FormEvent) {
    e.preventDefault();
    if (!r || notes === null) return;
    setError(null);
    try { await api(`/training/records/${r.id}/`, { method: "PATCH", body: { notes, version: r.version } }); setNotes(null); rec.reload(); }
    catch (err) { setError(err); }
  }
  return (
    <>
      <p><Link to="/training">{t("common.back")}</Link></p>
      <ErrorNotice error={error ?? rec.error} />
      {rec.loading && !r ? <Loading /> : null}
      {r && (
        <section className="card">
          <div className="row row-between">
            <h1 className="flush">{r.personnel.full_name}</h1>
            <Chip tone={statusTone(r.status)}>{t(`tstatus.${r.status}` as Key)}</Chip>
          </div>
          <p className="muted">{name(r.personnel.org_unit)}</p>
          <div className="stat"><span>{t("tr.course")}</span><b>{name(r.course)}</b></div>
          <div className="stat"><span>{t("tr.start")}</span><b>{r.start_date}</b></div>
          <div className="stat"><span>{t("tr.end")}</span><b>{r.end_date ?? "-"}</b></div>
          <div className="stat"><span>{t("tr.completedOn")}</span><b>{r.completed_on ?? "-"}</b></div>
          <div className="stat"><span>{t("tr.notes")}</span><b>{r.notes || "-"}</b></div>
          {can("training.manage") && open && (
            <>
              <div className="row mt-1">
                {r.status === "enrolled" && <button onClick={() => void setStatus("in_progress")}>{t("tr.markStart")}</button>}
                {r.status === "in_progress" && <button onClick={() => void setStatus("completed")}>{t("tr.markComplete")}</button>}
                {r.status === "in_progress" && <button className="danger" onClick={() => void setStatus("failed")}>{t("tr.markFail")}</button>}
                <button className="secondary" onClick={() => void setStatus("withdrawn")}>{t("tr.markWithdraw")}</button>
              </div>
              {r.status === "in_progress" && (
                <Field label={t("tr.completedOn")}><input type="date" max={today()} value={completedOn} onChange={(e) => setCompletedOn(e.target.value)} /></Field>
              )}
              <form onSubmit={(e) => void saveNotes(e)} className="mt-1">
                <Field label={t("tr.notes")}><input value={notes ?? r.notes} maxLength={300} onChange={(e) => setNotes(e.target.value)} /></Field>
                <button type="submit" className="secondary" disabled={notes === null}>{t("common.save")}</button>
              </form>
            </>
          )}
        </section>
      )}
    </>
  );
}
