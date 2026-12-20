import { useI18n, type Key } from "../i18n";

// Official names as printed on each emblem. Change a name here if the approved wording differs.
const INSTITUTIONS: { img: string; name: string; alt: string; note: Key }[] = [
  { img: "/ppg-logo.jpg", name: "Ciidanka Madaxtooyada Puntland", alt: "Puntland Presidential Guard logo", note: "inst.defence" },
];

export function Institutions() {
  const { t } = useI18n();
  return (
    <>
      <h1>{t("nav.institutions")}</h1>
      <InstitutionsStrip />
    </>
  );
}

/** Emblems of the institutions the HQ references; shown at the foot of the Organization page. */
export function InstitutionsStrip() {
  const { t } = useI18n();
  return (
    <>
      <p className="muted">{t("inst.intro")}</p>
      <div style={{ display: "grid", gap: "1rem", gridTemplateColumns: "repeat(auto-fit, minmax(14rem, 1fr))" }}>
        {INSTITUTIONS.map((i) => (
          <section className="panel text-center" key={i.name}>
            <img src={i.img} alt={i.alt} width={128} height={128} style={{ borderRadius: 8 }} />
            <h2>{i.name}</h2>
            <p className="muted">{t(i.note)}</p>
          </section>
        ))}
      </div>
    </>
  );
}
