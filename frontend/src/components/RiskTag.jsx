// Risk is shown with a word as well as a colour, so it never depends on colour alone
export function triage(score) {
  if (score >= 90) return { label: "Critical", bar: "bg-triage-red", text: "text-triage-red" };
  if (score >= 70) return { label: "High", bar: "bg-triage-orange", text: "text-triage-orange" };
  return { label: "Elevated", bar: "bg-triage-yellow", text: "text-[#8a6a00]" };
}

export default function RiskTag({ score }) {
  const t = triage(score);
  return (
    <div className={`font-mono text-sm font-medium ${t.text}`}>
      {score}
      <span className="ml-1.5 font-sans text-xs font-normal text-ink-soft">{t.label}</span>
    </div>
  );
}
