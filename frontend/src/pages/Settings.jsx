import { useEffect, useRef } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import MainLayout from "@/components/layout/MainLayout";
import { useUser } from "@/lib/UserContext";
import { cn } from "@/lib/utils";
import { GROUPS, panesFor } from "@/pages/settings/panes";

// Settings, in tabs: the person's own ones first, then (for admins) the ones for the whole
// firm. Each tab has its own address (/settings/<tab>), so a link or the Back button lands
// on the right one. The tabs are listed in pages/settings/panes.js.

function TabLink({ pane, active, compact }) {
  const Icon = pane.icon;
  const ref = useRef(null);
  // On a phone the row of tabs scrolls: keep the open one in view.
  useEffect(() => {
    if (compact && active) ref.current?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }, [compact, active]);
  return (
    <Link
      ref={ref}
      to={`/settings/${pane.key}`}
      aria-current={active ? "page" : undefined}
      className={cn(
        "relative flex shrink-0 items-center gap-3 rounded-md text-sm",
        "transition-[background-color,color,transform] duration-100 ease-out active:scale-[0.98]",
        "motion-reduce:transition-none motion-reduce:active:scale-100",
        "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50",
        compact ? "px-3 py-1.5" : "px-3 py-2",
        active ? "bg-accent font-semibold text-ink" : "text-muted-foreground hover:bg-muted hover:text-foreground",
      )}
    >
      {/* the same bronze mark as the main menu: you are here */}
      {active && !compact && <span className="absolute bottom-1.5 left-0 top-1.5 w-[3px] rounded-r bg-brand" aria-hidden />}
      <Icon className="h-4 w-4 shrink-0" aria-hidden />
      {pane.label}
    </Link>
  );
}

export default function Settings() {
  const { pane: paneKey } = useParams();
  const { user } = useUser();
  if (!user) return <MainLayout />;

  const panes = panesFor(user);
  const pane = panes.find((p) => p.key === paneKey);
  if (!pane) return <Navigate to={`/settings/${panes[0].key}`} replace />;

  const groups = GROUPS.map((g) => ({ ...g, panes: panes.filter((p) => p.group === g.key) })).filter((g) => g.panes.length);
  const Pane = pane.component;

  return (
    <MainLayout>
      <div className="p-6">
        <h1 className="text-[1.375rem] font-bold tracking-tight">Settings</h1>

        <div className="mt-5 flex flex-col gap-6 md:mt-6 md:flex-row md:items-start md:gap-10">
          <nav aria-label="Settings" className="md:sticky md:top-6 md:w-52 md:shrink-0">
            {/* Phones: one row of tabs that scrolls sideways */}
            <div className="-mx-6 flex gap-1 overflow-x-auto px-6 pb-1 [scrollbar-width:none] md:hidden">
              {panes.map((p) => <TabLink key={p.key} pane={p} active={p.key === pane.key} compact />)}
            </div>
            {/* Wider screens: a list in groups, like the main menu */}
            <div className="hidden space-y-5 md:block">
              {groups.map((g) => (
                <div key={g.key} className={cn("space-y-1", !g.label && "border-t border-border pt-4")}>
                  {g.label && <p className="px-3 pb-1 text-[0.6875rem] font-medium text-muted-foreground">{g.label}</p>}
                  {g.panes.map((p) => <TabLink key={p.key} pane={p} active={p.key === pane.key} />)}
                </div>
              ))}
            </div>
          </nav>

          {/* keyed by tab, so a new tab eases in instead of swapping in place */}
          <div key={pane.key} className="min-w-0 max-w-3xl flex-1 animate-in fade-in duration-150 motion-reduce:animate-none">
            <Pane />
          </div>
        </div>
      </div>
    </MainLayout>
  );
}
