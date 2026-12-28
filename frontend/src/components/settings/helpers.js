// Shared by the Settings tabs (kept apart from parts.jsx so fast refresh keeps working).

export const selectClass =
  "h-9 w-full rounded-md border border-input bg-card px-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-60";

// The server keeps times in UTC without saying so.
export const dayOf = (value) => (value ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`).toLocaleDateString() : null);
