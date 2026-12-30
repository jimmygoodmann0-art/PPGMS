import { lazy, type ComponentType } from "react";

const KEY = "ppgms.pageReload";
const flag = (set?: boolean): boolean => {
  try {
    if (set === true) sessionStorage.setItem(KEY, "1");
    if (set === false) sessionStorage.removeItem(KEY);
    return sessionStorage.getItem(KEY) === "1";
  } catch { return true; } // no storage: never reload on our own, or it could loop
};

/**
 * A page whose code is fetched when it is first opened. After a new version is deployed the old page files are gone, so an app that was
 * left open cannot fetch them: it then reloads once to pick up the new version. If that does not help, the page boundary says so.
 */
export function lazyPage<K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K) {
  return lazy(async () => {
    try {
      const m = await load();
      flag(false);
      return { default: m[name] };
    } catch (e) {
      if (navigator.onLine && !flag()) {
        flag(true);
        window.location.reload();
        return new Promise<never>(() => undefined);
      }
      throw e;
    }
  });
}
