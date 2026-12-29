const metrics = [
  ["Trading Mode", "PAPER", "Live orders disabled"],
  ["Engine", "STOPPED", "Scheduler not initialized"],
  ["Broker", "NOT CONNECTED", "Shoonya session required"],
  ["Market Feed", "OFFLINE", "Waiting for broker adapter"],
];

export default function Home() {
  return (
    <main className="min-h-screen p-6 lg:p-10">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[.28em] text-cyan-400">Shoonya · Algo terminal</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">Gainers &amp; Losers</h1>
          <p className="muted mt-2 text-sm">NSE F&amp;O strategy control center</p>
        </div>
        <div className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs font-semibold text-emerald-300">
          PAPER MODE · LIVE DISABLED
        </div>
      </header>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(([label, value, detail]) => (
          <article className="panel p-5" key={label}>
            <p className="muted text-xs uppercase tracking-wider">{label}</p>
            <p className="mt-3 text-xl font-semibold">{value}</p>
            <p className="muted mt-2 text-xs">{detail}</p>
          </article>
        ))}
      </section>

      <section className="mt-6 grid gap-4 xl:grid-cols-2">
        {["Top F&O Gainers", "Top F&O Losers"].map((title) => (
          <article className="panel min-h-64 p-5" key={title}>
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">{title}</h2>
              <span className="muted text-xs">Awaiting live market feed</span>
            </div>
            <div className="mt-12 rounded-lg border border-dashed border-slate-700 p-8 text-center">
              <p className="text-sm text-slate-300">No market snapshot available</p>
              <p className="muted mt-2 text-xs">Connect Shoonya and initialize the scanner to load verified quotes.</p>
            </div>
          </article>
        ))}
      </section>

      <section className="panel mt-6 p-5">
        <h2 className="font-semibold">System readiness</h2>
        <p className="muted mt-2 text-sm">The dashboard intentionally shows no fabricated prices, positions, or P&amp;L. Backend health and broker readiness checks will populate this panel as integrations are implemented.</p>
      </section>
    </main>
  );
}
