// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import { ThemeProvider } from "../theme/ThemeContext";
import { Login } from "../pages/Login";
import { IdleGuard } from "./IdleGuard";

const h = vi.hoisted(() => ({
  lastApi: 0, logout: vi.fn(() => Promise.resolve()), keepAlive: vi.fn(() => Promise.resolve()),
  me: { session: { idle_seconds: 1800, warn_seconds: 120, absolute_remaining: 43200 } },
}));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ me: h.me, logout: h.logout, keepAlive: h.keepAlive, offline: false, login: vi.fn() }) }));
vi.mock("../api/client", async (original) => ({ ...(await original<object>()), getLastApiAt: () => h.lastApi, api: () => Promise.resolve({}) }));

const wait = (seconds: number) => act(() => { vi.advanceTimersByTime(seconds * 1000); });
const mount = () => render(<I18nProvider><IdleGuard /></I18nProvider>);
const warning = () => screen.queryByRole("dialog");
// one minute of safety margin, then the two-minute warning: 1800 - 60 - 120
const QUIET = 1620;

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear(); sessionStorage.clear(); localStorage.setItem("ppgms.lang", "en");
  h.lastApi = Date.now(); h.logout.mockClear(); h.keepAlive.mockClear();
  h.me = { session: { idle_seconds: 1800, warn_seconds: 120, absolute_remaining: 43200 } };
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("IdleGuard", () => {
  it("warns before the idle limit, and Stay signed in renews the session", () => {
    mount();
    wait(QUIET - 5);
    expect(warning()).toBeNull();
    wait(10);
    expect(warning()).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Stay signed in" }));
    expect(h.keepAlive).toHaveBeenCalledTimes(1);
    wait(QUIET - 5);
    expect(warning()).toBeNull();
    expect(h.logout).not.toHaveBeenCalled();
  });

  it("signs out when nobody answers, before the server would, and leaves a note for the sign-in page", () => {
    mount();
    wait(1735);
    expect(h.logout).not.toHaveBeenCalled();
    wait(10);
    expect(h.logout).toHaveBeenCalledTimes(1);
    expect(sessionStorage.getItem("hq.idleSignedOut")).toBe("1");
  });

  it("someone typing a long form is never warned, and the server is told", () => {
    mount();
    for (let i = 0; i < 80; i += 1) { wait(30); fireEvent.keyDown(window, { key: "a" }); }
    expect(warning()).toBeNull();
    expect(h.keepAlive).toHaveBeenCalled();
    expect(h.logout).not.toHaveBeenCalled();
  });

  it("a phone sharing a vehicle's position stays signed in without being touched", () => {
    mount();
    for (let i = 0; i < 120; i += 1) { wait(30); h.lastApi = Date.now(); }
    expect(warning()).toBeNull();
    expect(h.logout).not.toHaveBeenCalled();
  });

  it("says when the limit on one sign-in is near", () => {
    h.me = { session: { idle_seconds: 1800, warn_seconds: 120, absolute_remaining: 400 } };
    const { container } = mount();
    wait(60);
    expect(container.querySelector(".idle-banner")).toBeNull();
    wait(60);
    expect(container.querySelector(".idle-banner")?.textContent).toContain("Save your work");
  });
});

describe("Sign-in page after an idle sign-out", () => {
  it("says why, once", () => {
    sessionStorage.setItem("hq.idleSignedOut", "1");
    render(<ThemeProvider><I18nProvider><Login /></I18nProvider></ThemeProvider>);
    expect(screen.getByText(/signed out because there was no activity/)).toBeTruthy();
    expect(sessionStorage.getItem("hq.idleSignedOut")).toBeNull();
  });
});
