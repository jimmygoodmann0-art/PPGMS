import { Component, type ReactNode } from "react";
import { useI18n } from "../i18n";
import { EmptyState } from "./ui";

function Failed() {
  const { t } = useI18n();
  return <EmptyState icon="alert" title={t("page.failed")} hint={t("page.failedHint")}
                     action={<button type="button" onClick={() => window.location.reload()}>{t("common.retry")}</button>} />;
}

/** Keeps the menu usable when one page cannot be opened (no signal while its code was being fetched, or a fault in the page). */
export class PageBoundary extends Component<{ path: string; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidUpdate(prev: { path: string }) {
    if (this.state.failed && prev.path !== this.props.path) this.setState({ failed: false });
  }
  render() { return this.state.failed ? <Failed /> : this.props.children; }
}
