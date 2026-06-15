"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, BookMarked, Crown, Radar, Network } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const NAV = [
  { href: "/", label: "Command", icon: Activity, hint: "Run control & oscillation" },
  { href: "/arena", label: "Arena", icon: Radar, hint: "Live generation loop" },
  { href: "/codex", label: "Codex", icon: BookMarked, hint: "Discovered typologies" },
  { href: "/intel", label: "Intel", icon: Network, hint: "Personas & corpus" },
];

export function Sidebar() {
  const pathname = usePathname();
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let alive = true;
    const ping = () =>
      api.health().then(() => alive && setOnline(true)).catch(() => alive && setOnline(false));
    ping();
    const id = setInterval(ping, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  return (
    <aside className="hidden md:flex fixed inset-y-0 left-0 w-[248px] flex-col border-r hairline px-4 py-6 z-20"
      style={{ borderColor: "var(--border)", background: "rgba(7,8,12,.72)", backdropFilter: "blur(14px)" }}>
      <Link href="/" className="flex items-center gap-3 px-2 mb-9">
        <div className="grid place-items-center h-9 w-9 rounded-xl glow-crimson"
          style={{ background: "linear-gradient(150deg,#ff3b6b,#7a1030)" }}>
          <Crown size={18} strokeWidth={2.4} color="#fff" />
        </div>
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight">RED QUEEN</div>
          <div className="kicker" style={{ fontSize: 9 }}>AML CO-EVOLUTION</div>
        </div>
      </Link>

      <nav className="flex flex-col gap-1">
        {NAV.map((n) => {
          const active = n.href === "/" ? pathname === "/" : pathname.startsWith(n.href);
          const Icon = n.icon;
          return (
            <Link key={n.href} href={n.href}
              className="group relative flex items-center gap-3 rounded-xl px-3 py-2.5 transition-colors"
              style={{
                background: active ? "rgba(255,59,107,.10)" : "transparent",
                color: active ? "var(--text)" : "var(--text-dim)",
              }}>
              {active && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 h-5 w-[3px] rounded-full"
                  style={{ background: "var(--crimson)" }} />
              )}
              <Icon size={17} strokeWidth={active ? 2.4 : 2}
                color={active ? "var(--crimson)" : "currentColor"} />
              <div className="flex-1">
                <div className="text-[13.5px] font-semibold">{n.label}</div>
                <div className="text-[10.5px] text-faint">{n.hint}</div>
              </div>
            </Link>
          );
        })}
      </nav>

      <div className="mt-auto px-2">
        <div className="flex items-center gap-2 text-[11px] text-faint">
          <span className={`dot ${online ? "dot-live" : ""}`}
            style={{ background: online === null ? "#555" : online ? undefined : "#ff3b6b" }} />
          <span className="mono">
            {online === null ? "connecting…" : online ? "engine online" : "engine offline"}
          </span>
        </div>
        <div className="text-[10px] text-faint mt-2 leading-relaxed">
          Synthetic sandbox · detection signatures only · defensive research
        </div>
      </div>
    </aside>
  );
}
