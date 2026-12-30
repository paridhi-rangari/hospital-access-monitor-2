import { useState } from "react";
import { api, saveSession } from "../api";

export default function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api("/login", { method: "POST", form: { username, password } });
      saveSession({ token: data.access_token, role: data.role, username });
      const me = await api("/me");
      const session = {
        token: data.access_token,
        role: data.role,
        username,
        name: me.full_name,
        department: me.department,
      };
      saveSession(session);
      onLogin(session);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const field =
    "mt-1 w-full border border-rule bg-white px-3 py-2 text-sm text-ink outline-none focus:border-ink";

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="flex items-center gap-2.5">
          <span className="h-3.5 w-3.5 rounded-sm bg-triage-red" aria-hidden="true" />
          <span className="text-[15px] font-semibold tracking-tight">Access Monitor</span>
        </div>

        <h1 className="mt-10 text-2xl font-semibold tracking-tight">
          Sign in to review record access
        </h1>
        <p className="mt-2 text-sm text-ink-soft">Use your hospital staff account.</p>

        <form onSubmit={submit} className="mt-8 space-y-4">
          <label className="block text-sm font-medium">
            Username
            <input
              className={field}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label className="block text-sm font-medium">
            Password
            <input
              className={field}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </label>

          {error && (
            <div role="alert" className="border-l-4 border-triage-red bg-white px-3 py-2 text-sm">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="w-full bg-ink px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-ink-soft disabled:opacity-60"
          >
            {busy ? "Signing in..." : "Sign in"}
          </button>
        </form>

        {import.meta.env.DEV && (
          <p className="mt-8 text-xs text-ink-soft">
            Demo account: security_officer57. Every record in this system is fake.
          </p>
        )}
      </div>
    </div>
  );
}
