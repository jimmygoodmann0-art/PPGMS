// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { I18nProvider } from "../i18n";
import { AskDialog, ask, askConfirm, askText, type Answers } from "./AskDialog";

beforeAll(() => { // jsdom may not implement modal dialogs
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
  HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };
});
afterEach(cleanup);
const mount = () => render(<I18nProvider><AskDialog /></I18nProvider>);
/** act() would wait for the answer, so the pending question is handed back inside an object. */
const begin = async <T,>(start: () => Promise<T>) => { const box = {} as { answer: Promise<T> }; await act(async () => { box.answer = start(); }); return box; };

describe("AskDialog", () => {
  it("answers yes and no, and focuses Cancel for a dangerous action", async () => {
    mount();
    const yes = await begin(() => askConfirm("Sign off?"));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await yes.answer).toBe(true);
    const no = await begin(() => askConfirm("Remove?", { danger: true }));
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await no.answer).toBe(false);
  });

  it("does not accept an empty required answer, and trims what is typed", async () => {
    mount();
    const q = await begin(() => askText("Reason"));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByRole("alert").textContent).toBe("Fill in this field first.");
    fireEvent.change(screen.getByRole("textbox", { name: "Reason" }), { target: { value: "  wrong unit " } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await q.answer).toBe("wrong unit");
  });

  it("keeps the question open while the page's own check fails, and leaves a raw value alone", async () => {
    mount();
    const q = await begin(() => ask({ title: "T", fields: [{ name: "v", label: "Value", raw: true }], validate: (a: Answers) => (a.v === "same" ? "Already recorded" : undefined) }));
    fireEvent.change(screen.getByLabelText("Value"), { target: { value: "same" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByText("Already recorded")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Value"), { target: { value: " kept " } });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await q.answer).toEqual({ v: " kept " });
  });

  it("treats a missing dialog as cancelled rather than as agreement", async () => {
    expect(await askConfirm("Delete?")).toBe(false);
  });
});
