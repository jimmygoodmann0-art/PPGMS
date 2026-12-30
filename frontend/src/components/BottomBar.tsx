import { Link } from "react-router-dom";
import { useI18n, type Key } from "../i18n";
import { Icon, type IconName } from "./Icon";

export type BottomItem = { icon: IconName; label: Key; show: boolean; badge?: number } & ({ to: string; onClick?: never } | { to?: never; onClick: () => void });

/** Phones only: the screens people open most, within reach of a thumb. */
export function BottomBar({ items, isHere }: { items: BottomItem[]; isHere: (to: string) => boolean }) {
  const { t } = useI18n();
  return (
    <nav className="bottom-bar" aria-label={t("nav.quick")}>
      {items.filter((i) => i.show).map((i) => {
        const inside = (
          <>
            <span className="bb-ico"><Icon name={i.icon} size={22} />{i.badge ? <span className="bb-badge" aria-hidden="true">{i.badge > 99 ? "99+" : i.badge}</span> : null}</span>
            <span className="bb-label">{t(i.label)}{i.badge ? <span className="sr-only"> ({i.badge})</span> : null}</span>
          </>
        );
        return i.to !== undefined
          ? <Link key={i.label} to={i.to} aria-current={isHere(i.to) ? "page" : undefined}>{inside}</Link>
          : <button key={i.label} type="button" onClick={i.onClick}>{inside}</button>;
      })}
    </nav>
  );
}
