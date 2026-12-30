import { useEffect, useRef, useState, type FormEvent, type HTMLInputTypeAttribute } from "react";
import { useI18n } from "../i18n";
import { Field, Notice } from "./ui";

export interface AskField {
  name: string;
  label: string;
  initial?: string;
  required?: boolean;
  maxLength?: number;
  type?: HTMLInputTypeAttribute;
  inputMode?: "text" | "numeric" | "decimal";
  /** Longer answers, such as an explanation. */
  multiline?: boolean;
  /** Keep the text exactly as typed (a password); everything else is trimmed. */
  raw?: boolean;
}
export type Answers = Record<string, string>;
export interface AskOptions {
  title: string;
  message?: string;
  fields?: AskField[];
  /** Text of the main button; say what happens ("Void", "Sign off"), not "OK". */
  confirm?: string;
  /** The action destroys or stops something: the button is red and Cancel has the focus. */
  danger?: boolean;
  /** Information only: one button. */
  notice?: boolean;
  /** Return a message to keep the dialog open and show it. */
  validate?: (a: Answers) => string | undefined;
}

let handler: ((o: AskOptions) => Promise<Answers | null>) | null = null;

/** Opens the app's own dialog. Resolves with the answers, or null when the person cancels. */
export const ask = (o: AskOptions): Promise<Answers | null> => (handler ? handler(o) : Promise.resolve(null));
/** Yes or no. */
export const askConfirm = async (title: string, o: Omit<AskOptions, "title" | "fields"> = {}): Promise<boolean> => (await ask({ title, ...o })) !== null;
/** One required line of text (a reason, a reading); null when cancelled. */
export const askText = async (label: string, o: Partial<AskOptions> & { field?: Partial<AskField> } = {}): Promise<string | null> => {
  const { field, ...rest } = o;
  const a = await ask({ title: label, ...rest, fields: [{ name: "value", label, required: true, maxLength: 300, ...field }] });
  return a ? a.value : null;
};

/** Mounted once, next to the app. Replaces the browser's own confirm and prompt boxes. */
export function AskDialog() {
  const { t } = useI18n();
  const [opts, setOpts] = useState<AskOptions | null>(null);
  const [values, setValues] = useState<Answers>({});
  const [problem, setProblem] = useState("");
  const settle = useRef<((a: Answers | null) => void) | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const cancel = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    handler = (o) => new Promise((resolve) => {
      settle.current?.(null); // a second question replaces the first
      settle.current = resolve;
      setValues(Object.fromEntries((o.fields ?? []).map((f) => [f.name, f.initial ?? ""])));
      setProblem("");
      setOpts(o);
    });
    return () => { handler = null; settle.current?.(null); settle.current = null; };
  }, []);

  useEffect(() => {
    const el = dialog.current;
    if (!el || !opts) return;
    if (!el.open) el.showModal();
    if (opts.danger && !opts.fields?.length) cancel.current?.focus();
    else el.querySelector<HTMLElement>("input, textarea, button[type=submit]")?.focus();
  }, [opts]);

  const finish = (a: Answers | null) => {
    dialog.current?.close();
    setOpts(null);
    settle.current?.(a);
    settle.current = null;
  };
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!opts) return;
    const out = Object.fromEntries((opts.fields ?? []).map((f) => [f.name, f.raw ? values[f.name] : values[f.name].trim()]));
    if ((opts.fields ?? []).some((f) => f.required && !out[f.name])) { setProblem(t("ask.required")); return; }
    const bad = opts.validate?.(out);
    if (bad) { setProblem(bad); return; }
    finish(out);
  };
  const set = (name: string, v: string) => { setValues((old) => ({ ...old, [name]: v })); setProblem(""); };

  return (
    <dialog ref={dialog} className="stepup ask" aria-labelledby="ask-title" onCancel={(e) => { e.preventDefault(); finish(null); }}>
      {opts && (
        <form onSubmit={submit} noValidate>
          <h2 id="ask-title">{opts.title}</h2>
          {opts.message && <p className="muted">{opts.message}</p>}
          {opts.fields?.map((f) => {
            const same = f.label === opts.title; // the heading already says it: do not print it twice
            const props = { value: values[f.name] ?? "", maxLength: f.maxLength, required: f.required, "aria-label": same ? f.label : undefined };
            const input = f.multiline
              ? <textarea rows={3} {...props} onChange={(e) => set(f.name, e.target.value)} />
              : <input type={f.type ?? "text"} inputMode={f.inputMode} autoComplete="off" {...props} onChange={(e) => set(f.name, e.target.value)} />;
            return same ? <div key={f.name} className="field">{input}</div> : <Field key={f.name} label={f.label}>{input}</Field>;
          })}
          {problem && <Notice kind="error">{problem}</Notice>}
          <div className="ask-actions">
            {!opts.notice && <button ref={cancel} type="button" className="secondary" onClick={() => finish(null)}>{t("common.cancel")}</button>}
            <button type="submit" className={opts.danger ? "danger" : undefined}>{opts.confirm ?? t(opts.notice ? "ask.close" : "ask.continue")}</button>
          </div>
        </form>
      )}
    </dialog>
  );
}
