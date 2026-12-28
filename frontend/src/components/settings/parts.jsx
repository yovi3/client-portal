import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

// The pieces every Settings tab is built from, so a new tab looks like the others
// without thinking about it:
//   SettingsSection  a heading, one line on what it's for, then the controls
//   ChoiceCard       one choice of several (a radio): "tile" side by side, "row" in a list
//   SettingsGroup    a card of rows, the way a form for one thing is laid out
//   SettingsRow      a label on the left, its control on the right (stacked on phones)
//   StatusBadge      ready, needs attention, or in use
//   PaneLoading      the shape of a tab while it loads

export function SettingsSection({ id, title, description, action, children, className }) {
  return (
    <section aria-labelledby={`${id}-title`} className={cn("space-y-3", className)}>
      <div className="flex items-end justify-between gap-4">
        <div className="space-y-0.5">
          <h3 id={`${id}-title`} className="text-[0.9375rem] font-semibold text-ink">{title}</h3>
          {description && <p className="text-[0.8125rem] leading-snug text-muted-foreground">{description}</p>}
        </div>
        {action && <div className="shrink-0">{action}</div>}
      </div>
      {children}
    </section>
  );
}

// Pressing gives way a little at once (on press, not on release), so the choice feels taken.
const pressable =
  "transition-[border-color,background-color,box-shadow,transform] duration-100 ease-out active:scale-[0.985] " +
  "motion-reduce:transition-none motion-reduce:active:scale-100 " +
  "focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 " +
  "disabled:cursor-not-allowed disabled:opacity-60 disabled:active:scale-100";

export function ChoiceCard({ selected, disabled, onSelect, label, variant = "tile", className, children }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      aria-label={label}
      disabled={disabled}
      onClick={() => !selected && onSelect?.()}
      className={cn(
        "relative flex w-full rounded-lg border text-left",
        variant === "tile" ? "flex-1 flex-col items-start gap-2 p-4" : "items-start gap-3 px-3.5 py-3",
        selected ? "border-primary bg-accent ring-1 ring-primary" : "border-border bg-card hover:border-primary/50",
        pressable,
        className,
      )}
    >
      {variant === "tile" ? (
        selected && <Check className="absolute right-3 top-3 h-4 w-4 text-primary" aria-hidden />
      ) : (
        <span
          aria-hidden
          className={cn(
            "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors duration-100",
            selected ? "border-primary bg-primary" : "border-input bg-card",
          )}
        >
          <span className={cn("h-1.5 w-1.5 rounded-full bg-primary-foreground", !selected && "invisible")} />
        </span>
      )}
      {children}
    </button>
  );
}

export function SettingsGroup({ className, children }) {
  return <div className={cn("divide-y divide-border overflow-hidden rounded-lg border border-border bg-card", className)}>{children}</div>;
}

export function SettingsRow({ label, htmlFor, hint, children }) {
  return (
    <div className="grid gap-1.5 px-4 py-3.5 sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-4">
      <label htmlFor={htmlFor} className="pt-2 text-sm font-medium text-ink sm:pt-1.5">{label}</label>
      <div className="min-w-0 space-y-1.5">
        {children}
        {hint && <div className="text-xs text-muted-foreground">{hint}</div>}
      </div>
    </div>
  );
}

const TONES = {
  ready: "bg-success/10 text-success",
  attention: "bg-warning/10 text-warning",
  active: "bg-primary/10 text-primary",
};

export function StatusBadge({ tone = "ready", children }) {
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium", TONES[tone])}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {children}
    </span>
  );
}

export function PaneLoading({ rows = 3 }) {
  return (
    <div className="space-y-2" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="h-14 rounded-lg bg-muted motion-safe:animate-pulse" />
      ))}
    </div>
  );
}
