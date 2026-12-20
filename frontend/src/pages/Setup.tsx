import { useEffect, useState, type FormEvent } from "react";
import { ApiError, api } from "../api/client";
import { Field, Loading, Notice } from "../components/ui";
import { useI18n } from "../i18n";
import { ThemeToggle } from "../theme/ThemeToggle";

type State = "loading" | "open" | "closed" | "disabled" | "initialising" | "unreachable";

/**
 * First-run setup: create the first administrator. Reachable at /setup without signing in, so the server only allows it while
 * PPGMS_SETUP_TOKEN is set, no administrator exists yet, and the person types that token. (English only: it is shown once, to
 * whoever is installing the system.)
 */
export function Setup() {
  const { t } = useI18n();
  const [state, setState] = useState<State>("loading");
  const [token, setToken] = useState("");
  const [username, setUsername] = useState("superadmin");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [created, setCreated] = useState<string | null>(null);

  async function load() {
    setState("loading");
    try {
      const r = await api<{ state: Exclude<State, "loading" | "unreachable"> }>("/setup/status/");
      setState(r.state);
    } catch { setState("unreachable"); }
  }
  useEffect(() => { void load(); }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== confirm) { setError("The two passwords do not match."); return; }
    setBusy(true);
    try {
      const r = await api<{ username: string }>("/setup/admin/", {
        method: "POST", body: { token: token.trim(), username: username.trim(), full_name: fullName.trim(), password },
      });
      setCreated(r.username);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.status === 429 ? "Too many attempts. Wait a minute and try again." : err.body.detail ?? "Setup failed.");
        if (err.status === 404) void load(); // setup closed while the form was open
      } else setError("Setup failed.");
    } finally { setBusy(false); }
  }

  let body;
  if (created) {
    body = (
      <>
        <Notice>Administrator <b>{created}</b> created.</Notice>
        <p>Sign in with that username and your password. You will be asked to set up an authenticator app (such as Google Authenticator) the first time.</p>
        <p><strong>Now remove <code>PPGMS_SETUP_TOKEN</code> from the server settings</strong> so this page can never be used again.</p>
        <a className="btn" href="/">Go to sign in</a>
      </>
    );
  } else if (state === "loading") {
    body = <Loading />;
  } else if (state === "unreachable") {
    body = (<><Notice kind="error">Cannot reach the server.</Notice><button type="button" onClick={() => void load()}>Try again</button></>);
  } else if (state === "disabled") {
    body = (
      <>
        <Notice kind="error">Setup is switched off.</Notice>
        <p>To create the first administrator here, add an environment variable named <code>PPGMS_SETUP_TOKEN</code> to the server, with a
          long random value (at least 16 characters), then redeploy and reload this page.</p>
      </>
    );
  } else if (state === "initialising") {
    body = (
      <>
        <Notice>The system is still loading its starting data. This takes about a minute after a deploy.</Notice>
        <button type="button" onClick={() => void load()}>Check again</button>
      </>
    );
  } else if (state === "closed") {
    body = (<><Notice>Setup is finished: an administrator already exists.</Notice><a className="btn" href="/">Go to sign in</a></>);
  } else {
    body = (
      <>
        <p>Create the first administrator account. You need the setup token that is saved on the server as <code>PPGMS_SETUP_TOKEN</code>.</p>
        {error && <Notice kind="error">{error}</Notice>}
        <form onSubmit={(e) => void submit(e)}>
          <Field label="Setup token">
            <input type="password" value={token} onChange={(e) => setToken(e.target.value)} autoComplete="off" autoCapitalize="none" required />
          </Field>
          <Field label="Username">
            <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none"
                   pattern="[a-z0-9][a-z0-9_.\-]{2,63}" title="3 to 64 characters: lowercase letters, digits, dot, dash or underscore" required />
          </Field>
          <Field label="Full name">
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" maxLength={150} required />
          </Field>
          <Field label="Password (at least 12 characters)">
            <input type={showPw ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)}
                   autoComplete="new-password" minLength={12} required />
          </Field>
          <Field label="Repeat password">
            <input type={showPw ? "text" : "password"} value={confirm} onChange={(e) => setConfirm(e.target.value)}
                   autoComplete="new-password" minLength={12} required />
          </Field>
          <label className="row"><input type="checkbox" checked={showPw} onChange={(e) => setShowPw(e.target.checked)} /> Show passwords</label>
          <div className="row">
            <button type="submit" disabled={busy}>{busy ? "Creating…" : "Create administrator"}</button>
            <a className="btn secondary" href="/">Back to sign in</a>
          </div>
        </form>
      </>
    );
  }

  return (
    <div className="auth">
      <div className="row row-between">
        <span className="brand">{t("app.name")}</span>
        <ThemeToggle />
      </div>
      <h1 className="mt-15">First-time setup</h1>
      {body}
    </div>
  );
}
