import { useState } from "react";
import { useFetch } from "../api/useFetch";
import { useI18n, type Key } from "../i18n";
import { formatDate, Chip, EmptyState, ErrorNotice, Loading } from "./ui";

type Item = {
  id: string; kind: string; date: string | null; until: string | null; state: string;
  label: { name_en: string; name_so: string } | null; old: string; new: string; detail: string;
};
type Data = { results: Item[]; sources: { leave: boolean; training: boolean; fitness: boolean } };

const KINDS = ["rank", "posting", "status", "department", "appointment", "leave", "training", "fitness"] as const;

/** One scrollable, dated timeline of a person's service: postings, ranks, status, appointments, and (where the reader may see them)
 *  leave, training and fitness. Fitness shows status and review date only. Filter by kind with the chips. */
export function PersonTimeline({ personId }: { personId: string }) {
  const { t, tr, lang, name } = useI18n();
  const data = useFetch<Data>(`/personnel/${personId}/timeline/`);
  const [only, setOnly] = useState<string>("");
  const items = data.data?.results ?? [];
  const present = KINDS.filter((k) => items.some((i) => i.kind === k));
  const shown = only ? items.filter((i) => i.kind === only) : items;

  const state = (i: Item) => {
    const key = i.kind === "leave" ? `lv.status.${i.state}` : i.kind === "training" ? `tstatus.${i.state}` : i.kind === "fitness" ? `ft.status.${i.state}`
      : i.kind === "appointment" ? `tl.appt.${i.state}` : "";
    return key ? tr(key) ?? i.state : "";
  };
  const text = (i: Item) => {
    if (i.label) return name(i.label);
    if (i.kind === "fitness") return t("tl.fitnessAssessed");
    const value = (v: string) => (i.kind === "status" ? tr(`pstatus.${v}`) ?? v : v);
    return i.old ? `${value(i.old)} → ${value(i.new)}` : value(i.new);
  };
  const range = (i: Item) => {
    const from = i.date ? formatDate(i.date, lang) : "";
    if (i.kind === "fitness") return i.until ? `${from} · ${t("tl.reviewDue", { date: formatDate(i.until, lang) })}` : from;
    return i.until ? `${from} – ${formatDate(i.until, lang)}` : from;
  };

  const years: { year: string; rows: Item[] }[] = [];
  for (const i of shown) {
    const y = i.date ? i.date.slice(0, 4) : "-";
    if (!years.length || years[years.length - 1].year !== y) years.push({ year: y, rows: [] });
    years[years.length - 1].rows.push(i);
  }

  return (
    <section className="card">
      <h2>{t("tl.title")}</h2>
      <ErrorNotice error={data.error} />
      {data.loading && !data.data ? <Loading /> : null}
      {data.data && items.length === 0 && <EmptyState icon="clock" title={t("tl.none")} />}
      {present.length > 1 && (
        <div className="row" role="group" aria-label={t("tl.filter")} style={{ marginBottom: ".75rem", flexWrap: "wrap" }}>
          <button type="button" className={only === "" ? "" : "secondary"} aria-pressed={only === ""} onClick={() => setOnly("")}>{t("tl.all")}</button>
          {present.map((k) => (
            <button key={k} type="button" className={only === k ? "" : "secondary"} aria-pressed={only === k} onClick={() => setOnly(k)}>{t(`tl.kind.${k}` as Key)}</button>
          ))}
        </div>
      )}
      {years.map((g) => (
        <div key={g.year}>
          <h3 className="muted" style={{ margin: ".75rem 0 .35rem" }}>{g.year}</h3>
          <ul className="timeline">
            {g.rows.map((i) => (
              <li key={i.id}>
                <b>{t(`tl.kind.${i.kind}` as Key)}</b> {text(i)} {state(i) && <Chip tone="draft">{state(i)}</Chip>}
                <div className="muted">{range(i)}{i.detail ? ` · ${i.detail}` : ""}</div>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
