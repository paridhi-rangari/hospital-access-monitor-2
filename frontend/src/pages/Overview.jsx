import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api";
import { shortDate, shortTime } from "../format";
import RiskTag, { triage } from "../components/RiskTag";

const axisTick = { fill: "#4b5b6c", fontSize: 12 };
const tooltipStyle = {
  backgroundColor: "#ffffff",
  border: "1px solid #d3dbe2",
  borderRadius: 4,
  color: "#14253a",
  fontSize: 13,
};

function Figure({ value, label, note }) {
  return (
    <div className="px-5 py-4">
      <div className="font-mono text-3xl font-medium tracking-tight">{value}</div>
      <div className="mt-1 text-sm">{label}</div>
      {note && <div className="text-xs text-ink-soft">{note}</div>}
    </div>
  );
}

function Panel({ title, note, children, className = "" }) {
  return (
    <section className={`border border-rule bg-white ${className}`}>
      <header className="border-b border-rule px-5 py-3">
        <h2 className="text-sm font-semibold">{title}</h2>
        {note && <p className="text-xs text-ink-soft">{note}</p>}
      </header>
      <div className="p-5">{children}</div>
    </section>
  );
}

export default function Overview() {
  const [summary, setSummary] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    Promise.all([api("/dashboard/summary"), api("/alerts?limit=8")])
      .then(([s, a]) => {
        if (alive) {
          setSummary(s);
          setAlerts(a);
        }
      })
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, []);

  if (error) {
    return (
      <div role="alert" className="max-w-xl border-l-4 border-triage-red bg-white px-4 py-3 text-sm">
        <p className="font-medium">The overview could not load.</p>
        <p className="mt-1 text-ink-soft">{error}</p>
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse bg-white" />
        <div className="h-72 animate-pulse bg-white" />
      </div>
    );
  }

  const { kpis } = summary;
  const reviewed = kpis.confirmed_alerts + kpis.false_alarms;
  const confirmRate = reviewed
    ? `${Math.round((kpis.confirmed_alerts / reviewed) * 100)}%`
    : "None yet";
  const byDay = summary.by_day.map((d) => ({ ...d, label: shortDate(d.day) }));

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>

      <div className="grid grid-cols-2 divide-x divide-y divide-rule border border-rule bg-white md:grid-cols-4 md:divide-y-0">
        <Figure value={kpis.access_logs.toLocaleString()} label="Record accesses" note="All time" />
        <Figure value={kpis.open_alerts.toLocaleString()} label="Open alerts" note="Waiting for review" />
        <Figure value={kpis.high_risk_open.toLocaleString()} label="Scored 80 or higher" note="Still open" />
        <Figure
          value={confirmRate}
          label="Confirmed after review"
          note={reviewed ? `${reviewed} reviewed` : "Nothing reviewed yet"}
        />
      </div>

      <Panel title="Needs review" note="Open alerts, highest risk first">
        <div className="-mx-5 -my-5 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-rule text-xs text-ink-soft">
              <tr>
                <th className="w-1 p-0" />
                <th className="px-5 py-2 font-medium">Risk</th>
                <th className="px-3 py-2 font-medium">Staff member</th>
                <th className="px-3 py-2 font-medium">Patient</th>
                <th className="px-3 py-2 font-medium">What triggered it</th>
                <th className="px-5 py-2 font-medium">When</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {alerts.map((a) => (
                <tr key={a.alert_id}>
                  <td className={`w-1 p-0 ${triage(a.risk_score).bar}`} />
                  <td className="px-5 py-3"><RiskTag score={a.risk_score} /></td>
                  <td className="px-3 py-3">
                    <div className="font-medium">{a.staff}</div>
                    <div className="text-xs capitalize text-ink-soft">
                      {a.role}, {a.staff_department}
                    </div>
                  </td>
                  <td className="px-3 py-3">
                    <div>{a.patient}</div>
                    <div className="text-xs text-ink-soft">{a.patient_department}</div>
                  </td>
                  <td className="max-w-sm px-3 py-3 text-ink-soft">{a.reason}</td>
                  <td className="whitespace-nowrap px-5 py-3 font-mono text-xs text-ink-soft">
                    {shortTime(a.accessed_at)}
                  </td>
                </tr>
              ))}
              {alerts.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-8 text-center text-ink-soft">
                    Nothing to review. New alerts appear here as soon as a risky access is logged.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="grid gap-6 xl:grid-cols-3">
        <Panel title="Alerts per day" className="xl:col-span-2">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byDay}>
                <CartesianGrid stroke="#e5eaee" vertical={false} />
                <XAxis dataKey="label" tick={axisTick} tickLine={false} axisLine={{ stroke: "#d3dbe2" }} />
                <YAxis tick={axisTick} tickLine={false} axisLine={false} allowDecimals={false} />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(20,37,58,0.06)" }} />
                <Bar dataKey="alerts" name="Alerts" fill="#14253a" radius={[2, 2, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel title="Alerts by staff department">
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.by_department} layout="vertical" margin={{ left: 8 }}>
                <CartesianGrid stroke="#e5eaee" horizontal={false} />
                <XAxis type="number" tick={axisTick} tickLine={false} axisLine={false} allowDecimals={false} />
                <YAxis
                  type="category"
                  dataKey="department"
                  width={110}
                  tick={axisTick}
                  tickLine={false}
                  axisLine={false}
                />
                <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(20,37,58,0.06)" }} />
                <Bar dataKey="alerts" name="Alerts" fill="#4b5b6c" radius={[0, 2, 2, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
      </div>

      <Panel title="Staff with the most alerts" note="Highest score shown on the right">
        <ul className="-my-3 divide-y divide-rule">
          {summary.top_staff.map((s) => (
            <li key={s.staff_id} className="flex items-center justify-between gap-4 py-3">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium">{s.full_name}</div>
                <div className="truncate text-xs capitalize text-ink-soft">
                  {s.role}, {s.department}
                </div>
              </div>
              <div className="flex items-center gap-6">
                <span className="font-mono text-sm">{s.alerts} alerts</span>
                <RiskTag score={s.max_risk} />
              </div>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}
