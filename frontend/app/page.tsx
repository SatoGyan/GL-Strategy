"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, ArrowDownRight, ArrowUpRight, Bot, CircleAlert, RefreshCw, ShieldCheck, Wifi, LogIn } from "lucide-react";

type Health = { status: string; service: string; trading_mode: string; live_trading_enabled: boolean };
type Readiness = { ready: boolean; mode: string; live_trading_enabled: boolean; checks: Record<string, string>; message: string };

const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function StatusPill({ value }: { value: string }) {
  const good = ["ok", "connected", "pass", "ready", "safe", "active", "session_active", "connected_fresh"].includes(value.toLowerCase());
  return <span className={good ? "status-good" : "status-muted"}>{value.replaceAll("_", " ")}</span>;
}

export default function Home() {
  const [health, setHealth] = useState<Health | null>(null);
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [brokerNotice, setBrokerNotice] = useState("");
  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [h, r] = await Promise.all([
        fetch(`${apiBase}/api/health`, { cache: "no-store" }),
        fetch(`${apiBase}/api/system/readiness`, { cache: "no-store" }),
      ]);
      if (!h.ok || !r.ok) throw new Error("Backend health endpoint returned an error");
      setHealth(await h.json());
      setReadiness(await r.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Backend unavailable");
      setHealth(null);
      setReadiness(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const brokerResult = new URLSearchParams(window.location.search).get("broker");
    if (brokerResult === "connected") setBrokerNotice("Shoonya account connected successfully.");
    if (brokerResult === "cancelled") setBrokerNotice("Shoonya login was cancelled.");
    if (brokerResult === "error") setBrokerNotice("Shoonya authentication failed. Please try again.");
    if (brokerResult) window.history.replaceState({}, "", window.location.pathname);
    void refresh();
    const timer = window.setInterval(() => void refresh(), 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const checks = readiness?.checks ?? {
    database: "not_checked", redis: "not_checked", trading_safety: "not_checked", shoonya: "not_configured", market_feed: "not_connected",
  };

  return (
    <main className="min-h-screen p-5 md:p-8">
      <header className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.28em] text-cyan-400">SHOONYA · ALGO TERMINAL</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">Gainers &amp; Losers</h1>
          <p className="muted mt-2 text-sm">NSE F&amp;O strategy control center · Asia/Kolkata</p>
        </div>
<div className="flex items-center gap-3">
          <span className="mode-pill"><ShieldCheck size={14}/> PAPER ONLY · LIVE DISABLED</span>
          {checks.shoonya !== "SESSION_ACTIVE" && (
            <button
              className="action-button inline-flex items-center gap-2"
              onClick={() => window.location.assign(apiBase + "/api/broker/shoonya/oauth/login")}
              aria-label="Connect Shoonya account"
            >
              <LogIn size={16}/> Connect Shoonya
            </button>
          )}
          <button className="icon-button" onClick={() => void refresh()} aria-label="Refresh status" disabled={loading}>
            <RefreshCw size={16} className={loading ? "animate-spin" : ""}/>
          </button>
        </div>
      </header>

      {brokerNotice && <div className="mb-5 rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-4 text-sm text-cyan-100">{brokerNotice}</div>}
      {error && <div className="mb-5 flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200"><CircleAlert size={17}/>{error}. Check NEXT_PUBLIC_API_URL and backend availability.</div>}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { label: "Trading mode", value: health?.trading_mode ?? "UNKNOWN", detail: "Live order execution is disabled", icon: ShieldCheck },
          { label: "Engine", value: "NOT STARTED", detail: "Persistent scheduler not implemented", icon: Bot },
          { label: "Shoonya broker", value: checks.shoonya ?? "unknown", detail: "OAuth session required", icon: Activity },
          { label: "Market feed", value: checks.market_feed ?? "unknown", detail: "Waiting for verified broker quotes", icon: Wifi },
        ].map((item) => <article className="panel p-5" key={item.label}>
          <div className="flex items-center justify-between"><p className="muted text-xs uppercase tracking-wider">{item.label}</p><item.icon size={18} className="text-cyan-400"/></div>
          <p className="mt-4 text-xl font-semibold uppercase">{item.value.replaceAll("_", " ")}</p>
          <p className="muted mt-2 text-xs">{item.detail}</p>
        </article>)}
      </section>

      <section className="mt-5 grid gap-4 xl:grid-cols-2">
        <article className="panel p-5">
          <div className="flex items-center justify-between"><h2 className="font-semibold">Top F&amp;O Gainers</h2><span className="muted text-xs">Top 20 · NSE F&amp;O</span></div>
          <div className="empty-state mt-5"><ArrowUpRight size={22} className="mx-auto text-emerald-400"/><p className="mt-3 text-sm font-medium">No verified market snapshot</p><p className="muted mt-2 text-xs">Live symbols and prices appear after Shoonya market-feed integration.</p></div>
        </article>
        <article className="panel p-5">
          <div className="flex items-center justify-between"><h2 className="font-semibold">Top F&amp;O Losers</h2><span className="muted text-xs">Top 20 · NSE F&amp;O</span></div>
          <div className="empty-state mt-5"><ArrowDownRight size={22} className="mx-auto text-rose-400"/><p className="mt-3 text-sm font-medium">No verified market snapshot</p><p className="muted mt-2 text-xs">Live symbols and prices appear after Shoonya market-feed integration.</p></div>
        </article>
      </section>

      <section className="panel mt-5 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Infrastructure readiness</h2><p className="muted mt-1 text-xs">{readiness?.message ?? "Waiting for backend status"}</p></div><StatusPill value={readiness?.ready ? "READY" : "NOT READY"}/></div>
        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Object.entries(checks).map(([key, value]) => <div className="rounded-lg border border-slate-700/70 bg-slate-950/40 p-3" key={key}><p className="muted text-xs uppercase">{key.replaceAll("_", " ")}</p><div className="mt-2"><StatusPill value={value}/></div></div>)}
        </div>
        <p className="muted mt-5 text-xs">Backend: {apiBase} · {health?.service ?? "not connected"} · Auto refresh: 15 seconds</p>
      </section>
    </main>
  );
}
