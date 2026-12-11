import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useRouterState } from "@tanstack/react-router";
import { Command } from "cmdk";
import {
  Activity,
  BookOpen,
  Boxes,
  CircleHelp,
  Command as CommandIcon,
  FileSearch,
  Gauge,
  Shield,
  ShieldAlert,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Toaster } from "sonner";

const navigation = [
  { to: "/", label: "Overview", icon: Gauge },
  { to: "/escalations", label: "Review queue", icon: ShieldAlert },
  { to: "/policies", label: "Policies", icon: Shield },
  { to: "/evidence", label: "Evidence", icon: FileSearch },
  { to: "/architecture", label: "Architecture", icon: Boxes },
] as const;

export function AppLayout({ children }: { children: ReactNode }) {
  const [paletteOpen, setPaletteOpen] = useState(false);
  const navigate = useNavigate();
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  });
  const health = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 10_000,
    retry: 1,
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  function go(path: (typeof navigation)[number]["to"]) {
    setPaletteOpen(false);
    void navigate({ to: path });
  }

  return (
    <div className="min-h-screen bg-[#090d13] text-slate-100">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[236px] border-r border-white/[0.06] bg-[#0c1119] px-4 py-5 lg:block">
        <Link to="/" className="flex items-center gap-3 px-2">
          <span className="grid size-9 place-items-center rounded-xl border border-emerald-200/20 bg-emerald-300/[0.08] text-emerald-200">
            <ShieldCheckIcon />
          </span>
          <span>
            <span className="block text-sm font-semibold tracking-wide">
              StepGuard
            </span>
            <span className="mono mt-0.5 block text-[9px] uppercase tracking-[0.18em] text-slate-600">
              Local control plane
            </span>
          </span>
        </Link>
        <div className="mono mb-2 mt-10 px-3 text-[9px] uppercase tracking-[0.2em] text-slate-600">
          Workspace
        </div>
        <nav aria-label="Main navigation" className="space-y-1">
          {navigation.map(({ to, label, icon: Icon }) => (
            <Link
              key={to}
              to={to}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-xs transition-colors",
                pathname === to
                  ? "bg-white/[0.07] text-white"
                  : "text-slate-500 hover:bg-white/[0.04] hover:text-slate-200",
              )}
            >
              <Icon className="size-4" />
              {label}
              {to === "/escalations" && (
                <Activity className="ml-auto size-3 text-slate-600" />
              )}
            </Link>
          ))}
        </nav>
        <div className="absolute inset-x-4 bottom-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
          <div className="flex items-center gap-2 text-[11px]">
            <span
              className={cn(
                "size-1.5 rounded-full",
                health.isSuccess ? "bg-emerald-300" : "bg-rose-300",
              )}
            />
            Gateway {health.isSuccess ? "connected" : "unavailable"}
          </div>
          <p className="mt-1.5 pl-3.5 text-[10px] text-slate-600">
            {health.data?.mode ?? "Checking local API"} mode
          </p>
        </div>
      </aside>
      <div className="lg:pl-[236px]">
        <header className="sticky top-0 z-10 flex h-14 items-center justify-between border-b border-white/[0.06] bg-[#090d13]/90 px-4 backdrop-blur-xl sm:px-7">
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span className="hidden sm:inline">StepGuard</span>
            <span className="hidden sm:inline text-slate-700">/</span>
            <span className="text-slate-300">
              {navigation.find((item) => item.to === pathname)?.label ??
                "Dashboard"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              className="h-8 gap-2 px-2.5 text-[11px] text-slate-500"
              onClick={() => setPaletteOpen(true)}
            >
              <CommandIcon className="size-3.5" />
              <span className="hidden sm:inline">Quick search</span>
              <kbd className="mono rounded border border-white/10 px-1 py-0.5 text-[9px]">
                ⌘K
              </kbd>
            </Button>
            <a
              className="grid size-8 place-items-center rounded-lg text-slate-500 hover:bg-white/[0.05] hover:text-slate-200"
              href="/docs"
              target="_blank"
              rel="noreferrer"
              aria-label="Open API documentation"
            >
              <BookOpen className="size-4" />
            </a>
          </div>
        </header>
        <main className="min-h-[calc(100vh-56px)] p-4 sm:p-7">{children}</main>
      </div>
      <Dialog open={paletteOpen} onOpenChange={setPaletteOpen}>
        <DialogContent className="top-[12vh] p-0">
          <DialogTitle className="sr-only">Quick navigation</DialogTitle>
          <DialogDescription className="sr-only">
            Search dashboard pages and actions.
          </DialogDescription>
          <Command className="overflow-hidden rounded-2xl">
            <Command.Input
              autoFocus
              placeholder="Search pages and actions…"
              className="h-12 w-full border-b border-white/[0.08] bg-transparent px-4 text-sm text-slate-100 outline-none placeholder:text-slate-600"
            />
            <Command.List className="max-h-72 overflow-y-auto p-2">
              <Command.Empty className="p-6 text-center text-xs text-slate-500">
                No results found.
              </Command.Empty>
              <Command.Group
                heading="Navigate"
                className="px-2 py-1 text-[10px] uppercase tracking-widest text-slate-600"
              >
                {navigation.map(({ to, label, icon: Icon }) => (
                  <Command.Item
                    key={to}
                    value={label}
                    onSelect={() => go(to)}
                    className="flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-xs text-slate-300 aria-selected:bg-white/[0.07] aria-selected:text-white"
                  >
                    <Icon className="size-4 text-slate-500" />
                    {label}
                  </Command.Item>
                ))}
                <Command.Item
                  value="API documentation"
                  onSelect={() => {
                    setPaletteOpen(false);
                    window.open("/docs", "_blank", "noopener,noreferrer");
                  }}
                  className="flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-xs text-slate-300 aria-selected:bg-white/[0.07]"
                >
                  <CircleHelp className="size-4 text-slate-500" />
                  API documentation
                </Command.Item>
              </Command.Group>
            </Command.List>
          </Command>
        </DialogContent>
      </Dialog>
      <Toaster theme="dark" position="bottom-right" richColors />
    </div>
  );
}

function ShieldCheckIcon() {
  return <Shield className="size-[18px]" />;
}
