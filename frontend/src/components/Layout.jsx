export default function Layout({ session, nav, page, setPage, onLogout, children }) {
  return (
    <div className="min-h-screen md:flex">
      <aside className="flex flex-col gap-4 border-b border-rule bg-white px-5 py-4 md:min-h-screen md:w-60 md:shrink-0 md:border-b-0 md:border-r md:py-6">
        <div className="flex items-center gap-2.5">
          <span className="h-3.5 w-3.5 rounded-sm bg-triage-red" aria-hidden="true" />
          <span className="text-[15px] font-semibold tracking-tight">Access Monitor</span>
        </div>

        <nav className="flex gap-1 md:mt-4 md:flex-1 md:flex-col" aria-label="Main">
          {nav.map((item) => (
            <button
              key={item.id}
              onClick={() => setPage(item.id)}
              aria-current={page === item.id ? "page" : undefined}
              className={`border-l-2 px-3 py-1.5 text-left text-sm transition-colors ${
                page === item.id
                  ? "border-ink font-medium text-ink"
                  : "border-transparent text-ink-soft hover:text-ink"
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="flex items-end justify-between gap-3 md:block md:border-t md:border-rule md:pt-4">
          <div>
            <div className="text-sm font-medium">{session.name || session.username}</div>
            <div className="text-xs capitalize text-ink-soft">
              {session.role.replace("_", " ")}
            </div>
          </div>
          <button
            onClick={onLogout}
            className="text-sm text-ink-soft underline underline-offset-4 hover:text-ink md:mt-3"
          >
            Sign out
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-5 py-6 md:px-10 md:py-8">{children}</main>
    </div>
  );
}
