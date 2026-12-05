import { Command } from "cmdk";
import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { getMeta } from "./api";
import { Configurator } from "./pages/Configurator";
import { Grid } from "./pages/Grid";
import { Radar } from "./pages/Radar";
import { Sources } from "./pages/Sources";
import type { Assumption } from "./types";
import { Button, cn } from "./ui";

type Preset = { query: string; peak: string; annual: string; nonce: number };

const links = [
  { to: "/", label: "Configurator", key: "c" },
  { to: "/radar", label: "Radar", key: "r" },
  { to: "/grid", label: "Grid data", key: "g" },
  { to: "/sources", label: "Data sources", key: "s" },
];

export function App() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [help, setHelp] = useState(false);
  const [can, setCan] = useState<string[]>([]);
  const [cannot, setCannot] = useState<string[]>([]);
  const [assumptions, setAssumptions] = useState<Assumption[]>([]);
  const [attribution, setAttribution] = useState("");
  const [preset, setPreset] = useState<Preset | null>(null);
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));

  useEffect(() => {
    void getMeta().then((meta) => {
      setCan(meta.can);
      setCannot(meta.cannot);
      setAssumptions(meta.assumptions);
      setAttribution(meta.attribution);
    });
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const meta = event.metaKey || event.ctrlKey;
      if (event.key === "Escape") {
        setOpen(false);
        setHelp(false);
        return;
      }
      if (meta && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
        return;
      }
      const target = event.target;
      const typing =
        target instanceof HTMLElement &&
        (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable);
      if (typing || meta) return;
      if (event.key === "?") setHelp(true);
      if (event.key === "g") {
        const next = (follow: KeyboardEvent) => {
          const map: Record<string, string> = { c: "/", r: "/radar", g: "/grid", s: "/sources" };
          const path = map[follow.key];
          if (path) navigate(path);
          window.removeEventListener("keydown", next);
        };
        window.addEventListener("keydown", next, { once: true });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate]);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("bridge-theme", next ? "dark" : "light");
  }

  function applySample(query: string) {
    setPreset({ query, peak: "400", annual: "1200000", nonce: Date.now() });
    navigate("/");
    setOpen(false);
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[200px_1fr]">
      <aside className="flex flex-col border-b border-border md:min-h-screen md:border-b-0 md:border-r">
        <div className="px-3 py-3">
          <div className="font-medium tracking-tight">Bridge Power</div>
          <div className="text-[12px] text-muted-foreground">Indicative tools</div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 md:grid">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === "/"}
              className={({ isActive }) =>
                cn(
                  "rounded-md px-2 py-1.5 text-[13px]",
                  isActive ? "bg-muted font-medium" : "text-muted-foreground hover:bg-muted",
                )
              }
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto hidden px-3 py-3 text-[11px] leading-4 text-muted-foreground md:block">
          <p data-testid="boundary">Can: sizing, timelines, drafts, lookups. Cannot: binding capacity, engineering, permits, emissions, prices.</p>
          <p className="mt-2">{attribution}</p>
          <Button className="mt-3" variant="outline" size="sm" data-testid="theme-toggle" onClick={toggleTheme}>
            {dark ? "Light" : "Dark"}
          </Button>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-between border-b border-border px-4 py-2">
          <button
            className="h-8 rounded-md border border-border px-2 text-muted-foreground"
            onClick={() => setOpen(true)}
          >
            Search
            <kbd className="ml-2 text-[11px]">Ctrl K</kbd>
          </button>
          <span className="text-[12px] text-muted-foreground md:hidden" data-testid="boundary-mobile">
            Indicative only
          </span>
        </header>
        <main className="p-4">
          <Routes>
            <Route path="/" element={<Configurator assumptions={assumptions} preset={preset} />} />
            <Route path="/radar" element={<Radar />} />
            <Route path="/grid" element={<Grid />} />
            <Route path="/sources" element={<Sources />} />
          </Routes>
        </main>
      </div>
      {open ? (
        <div
          className="fixed inset-0 z-20 bg-black/40"
          onClick={() => setOpen(false)}
          onKeyDown={(event) => {
            if (event.key === "Escape") setOpen(false);
          }}
        >
          <div
            className="mx-auto mt-24 max-w-lg overflow-hidden rounded-md border border-border bg-card shadow-none"
            onClick={(event) => event.stopPropagation()}
            data-testid="command-palette"
          >
            <Command label="Command palette">
              <Command.Input
                data-testid="command-input"
                placeholder="Search tools and actions"
                className="h-10 w-full border-b border-border bg-transparent px-3 outline-none"
              />
              <Command.List className="max-h-72 overflow-auto p-1">
                <Command.Empty className="px-2 py-3 text-muted-foreground">No matching action.</Command.Empty>
                {links.map((link) => (
                  <Command.Item
                    key={link.to}
                    className="cursor-pointer rounded-md px-2 py-1.5 aria-selected:bg-muted"
                    onSelect={() => {
                      navigate(link.to);
                      setOpen(false);
                    }}
                  >
                    {link.label}
                  </Command.Item>
                ))}
                <Command.Item className="cursor-pointer rounded-md px-2 py-1.5 aria-selected:bg-muted" onSelect={() => applySample("1015")}>
                  Run sample 1015
                </Command.Item>
                <Command.Item
                  className="cursor-pointer rounded-md px-2 py-1.5 aria-selected:bg-muted"
                  onSelect={() => applySample("Damrak 1, Amsterdam")}
                >
                  Run sample Damrak 1
                </Command.Item>
                <Command.Item
                  className="cursor-pointer rounded-md px-2 py-1.5 aria-selected:bg-muted"
                  onSelect={() => {
                    toggleTheme();
                    setOpen(false);
                  }}
                >
                  Toggle theme
                </Command.Item>
                <Command.Item
                  className="cursor-pointer rounded-md px-2 py-1.5 aria-selected:bg-muted"
                  onSelect={() => {
                    setHelp(true);
                    setOpen(false);
                  }}
                >
                  Keyboard shortcuts
                </Command.Item>
              </Command.List>
            </Command>
          </div>
        </div>
      ) : null}
      {help ? (
        <div className="fixed inset-0 z-20 bg-black/40" onClick={() => setHelp(false)}>
          <div className="mx-auto mt-24 max-w-sm rounded-md border border-border bg-card p-3" onClick={(event) => event.stopPropagation()}>
            <h2 className="font-medium">Shortcuts</h2>
            <ul className="mt-2 grid gap-1 text-muted-foreground">
              <li>Ctrl K or Cmd K, command palette</li>
              <li>g then c, r, g, or s, switch tool</li>
              <li>?, this list</li>
            </ul>
            <p className="mt-3">Can: {can.join("; ") || "loading"}</p>
            <p className="mt-1">Cannot: {cannot.join("; ") || "loading"}</p>
            <Button className="mt-3" variant="outline" onClick={() => setHelp(false)}>
              Close
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
