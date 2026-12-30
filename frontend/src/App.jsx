import { useState } from "react";
import { clearSession, getSession } from "./api";
import Layout from "./components/Layout";
import Login from "./components/Login";
import Overview from "./pages/Overview";

const OFFICER_NAV = [{ id: "overview", label: "Overview" }];

export default function App() {
  const [session, setSession] = useState(getSession());
  const [page, setPage] = useState("overview");

  if (!session) return <Login onLogin={setSession} />;

  function logout() {
    clearSession();
    setSession(null);
  }

  const isOfficer = session.role === "security_officer";

  return (
    <Layout
      session={session}
      nav={isOfficer ? OFFICER_NAV : []}
      page={page}
      setPage={setPage}
      onLogout={logout}
    >
      {isOfficer ? (
        page === "overview" && <Overview />
      ) : (
        <div className="max-w-xl border border-rule bg-white p-6">
          <h1 className="text-lg font-semibold">Welcome, {session.name}</h1>
          <p className="mt-2 text-sm text-ink-soft">
            This dashboard is for security officers. Patient lookup for clinical staff is
            coming in a later step.
          </p>
        </div>
      )}
    </Layout>
  );
}
