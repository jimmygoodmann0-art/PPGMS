// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { I18nProvider } from "../i18n";
import { RollCall } from "./RollCall";

vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ can: () => true, reload: vi.fn(), me: { id: "u1" }, loading: false }) }));
const rank = { code: "PPG-02", name_en: "Alifle", name_so: "Alifle" };
const person = (n: number, name: string, leave = false) => ({ id: `p${n}`, full_name: name, service_number: `S-${n}`, rank, attendance: null,
  leave: leave ? { code: "annual", name_en: "Annual", name_so: "Sannadle" } : null });
const sent: { url: string; body: unknown }[] = [];

beforeEach(() => {
  sent.length = 0;
  localStorage.setItem("ppgms.lang", "en");
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const reply = (data: unknown) => new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } });
    if (url.includes("/my-horin/")) return reply({ date: "2026-12-30", results: [{ id: "h1", code: "H1", name_en: "Escort", name_so: "Escort" }] });
    if (url.includes("/reasons/")) return reply({ results: [{ code: "illness", name_en: "Illness", name_so: "Jirro", requires_document: false }] });
    if (url.includes("/roll/")) return reply({ results: [person(1, "Axmed Cali"), person(2, "Cabdi Nuur"), person(3, "Faarax Jaamac", true)] });
    if (url.includes("/record/")) sent.push({ url, body: JSON.parse(String(init?.body)) });
    return reply({});
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

const rowOf = async (name: string) => (await screen.findByText(name)).closest("li") as HTMLElement;

describe("RollCall", () => {
  it("names who still needs a reason, then saves everyone once", async () => {
    render(<I18nProvider><RollCall /></I18nProvider>);
    const row = await rowOf("Cabdi Nuur");
    fireEvent.click(within(row).getByRole("button", { name: "Absent" }));
    expect(screen.getByRole("button", { name: /1 absent without a reason: Cabdi Nuur/ })).toBeTruthy();
    const save = screen.getByRole("button", { name: /^Save:/ }) as HTMLButtonElement;
    expect(save.disabled).toBe(true);
    await waitFor(() => expect(within(row).getByRole("option", { name: "Illness" })).toBeTruthy());
    fireEvent.change(within(row).getByRole("combobox"), { target: { value: "illness" } });
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0].body).toEqual({ org_unit: "h1", date: "2026-12-30", entries: [
      { personnel: "p1", status: "present" }, { personnel: "p2", status: "absent", reason: "illness" }, { personnel: "p3", status: "on_leave" }] });
  });

  it("filters what is shown without leaving anyone out of the save", async () => {
    render(<I18nProvider><RollCall /></I18nProvider>);
    await rowOf("Axmed Cali");
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.queryByText("Axmed Cali")).toBeNull();
    expect(screen.getByText("Faarax Jaamac")).toBeTruthy();
    expect(screen.getByText("Showing 1 of 3")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /^Save:/ }));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect((sent[0].body as { entries: unknown[] }).entries).toHaveLength(3);
  });
});
