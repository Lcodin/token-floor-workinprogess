"use client";

import { usePathname } from "next/navigation";
import { motion } from "motion/react";
import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { withBase } from "@/lib/paths";

const HOME_SECTIONS = [
  { id: "map", label: "Map" },
  { id: "history", label: "History" },
  { id: "economics", label: "Economics" },
  { id: "trajectories", label: "Trajectories" },
  { id: "ensemble", label: "Ensemble" },
  { id: "causal", label: "Causal" },
  { id: "commodity", label: "Commodity" },
  { id: "method", label: "Method" },
];

export function Nav() {
  const path = usePathname();
  const home = path === "/";
  const [active, setActive] = useState<string>("");
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);

  useEffect(() => {
    if (!home) return;
    const els = HOME_SECTIONS.map((s) => document.getElementById(s.id)).filter(Boolean) as HTMLElement[];
    const io = new IntersectionObserver(
      (entries) => {
        const vis = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
        if (vis) setActive(vis.target.id);
      },
      { rootMargin: "-35% 0px -55% 0px", threshold: [0, 0.2, 0.5] },
    );
    els.forEach((e) => io.observe(e));
    return () => io.disconnect();
  }, [home]);

  const items = [
    ...HOME_SECTIONS.map((s) => ({ href: `/#${s.id}`, label: s.label, key: s.id, on: home && active === s.id })),
    { href: "/lab/", label: "Lab", key: "lab", on: path.startsWith("/lab") },
    { href: "/engine/", label: "Engine", key: "engine", on: path.startsWith("/engine") },
    { href: "/research/", label: "Research", key: "research", on: path.startsWith("/research") },
  ];

  return (
    <header className={`fixed inset-x-0 top-0 z-50 transition-[background,border-color,backdrop-filter] duration-500 ${scrolled || !home ? "border-b border-line/80 bg-void/75 backdrop-blur-xl" : "border-b border-transparent"}`}>
      <nav className="mx-auto flex h-14 max-w-[1480px] items-center justify-between px-5 md:px-8" aria-label="Primary">
        <a href={withBase("/")} className="group flex items-center gap-2.5">
          <Logo />
          <span className="font-mono text-[12px] tracking-[0.28em] text-ink">TOKEN·FLOOR</span>
        </a>
        <ul className="hidden items-center gap-0.5 min-[1200px]:flex">
          {items.map((it) => (
            <li key={it.key} className="relative">
              <a href={withBase(it.href)} className={`relative block px-2.5 py-1.5 font-mono 2xl:px-3 text-[11px] uppercase tracking-[0.14em] transition-colors ${it.on ? "text-ink" : "text-mute hover:text-ink-2"}`}>
                {it.label}
                {it.on && <motion.span layoutId="nav-ind" className="absolute inset-x-2 -bottom-[11px] h-px bg-cyan shadow-[0_0_10px_rgb(62_230_255/0.9)]" transition={{ type: "spring", stiffness: 420, damping: 36 }} />}
              </a>
            </li>
          ))}
        </ul>
        <div className="hidden items-center gap-2 whitespace-nowrap font-mono text-[10px] uppercase tracking-[0.14em] text-mute min-[1400px]:flex">
          <span className="h-1.5 w-1.5 rounded-full bg-amber" />
          Conditional scenarios · not forecasts
        </div>
        <button className="p-1 text-ink-2 min-[1200px]:hidden" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? <X size={18} /> : <Menu size={18} />}
        </button>
      </nav>
      {open && (
        <motion.ul initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="border-t border-line bg-void/95 px-5 py-3 backdrop-blur-xl min-[1200px]:hidden">
          {items.map((it) => (
            <li key={it.key}>
              <a onClick={() => setOpen(false)} href={withBase(it.href)} className="block py-2 font-mono text-[12px] uppercase tracking-[0.14em] text-ink-2">
                {it.label}
              </a>
            </li>
          ))}
        </motion.ul>
      )}
    </header>
  );
}

/** Mark: a price curve settling onto a floor line. */
export function Logo({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden>
      <rect x="0.5" y="0.5" width="23" height="23" rx="2" stroke="#26374f" />
      <path d="M4 6 C 8 6, 9 15, 13 16 S 18 17, 20 17" stroke="#3ee6ff" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M4 19.5 H20" stroke="#e8edf4" strokeOpacity="0.55" strokeWidth="1" strokeDasharray="1.5 1.5" />
      <circle cx="20" cy="17" r="1.6" fill="#3ee6ff" />
    </svg>
  );
}
