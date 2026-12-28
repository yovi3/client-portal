import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";
import { STRESS_MODES, readStressMode, writeStressMode } from "./leadsStressData";

// Dev-only floating segmented control fixed at bottom-center of the viewport.
// Plain chrome (gray track, white active pill, system font) so it never reads as
// part of the UI under test. Instant switch; selection persists in ?data=.

export default function DevLeadsDataGate({ children }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlData = searchParams.get("data");
  const mode = readStressMode(`?${searchParams.toString()}`);

  // Keep ?data=<mode> in the URL when Leads calls setSearchParams({ lead }) internally.
  useEffect(() => {
    if (urlData && mode !== "demo") writeStressMode(mode);
    if (mode !== "demo" && urlData !== mode) {
      const next = new URLSearchParams(searchParams);
      next.set("data", mode);
      setSearchParams(next, { replace: true });
    }
  }, [mode, urlData, searchParams, setSearchParams]);

  const selectMode = (nextMode) => {
    if (nextMode === mode) return;
    writeStressMode(nextMode);
    const inConversations = Boolean(searchParams.get("lead") || searchParams.get("view") === "conversations");
    const next = new URLSearchParams();
    if (inConversations) next.set("view", "conversations");
    if (nextMode !== "demo") next.set("data", nextMode);
    setSearchParams(next, { replace: true });
  };

  return (
    <>
      {children(mode)}
      <div
        role="group"
        aria-label="Dev dataset switch"
        style={{
          position: "fixed",
          bottom: 12,
          left: "50%",
          transform: "translateX(-50%)",
          zIndex: 9999,
          display: "inline-flex",
          alignItems: "center",
          gap: 2,
          padding: 3,
          borderRadius: 9999,
          background: "#e5e7eb",
          boxShadow: "0 2px 10px rgba(0, 0, 0, 0.14)",
          border: "1px solid rgba(0, 0, 0, 0.08)",
          fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
          fontSize: 12,
          lineHeight: 1,
        }}
      >
        {STRESS_MODES.map((m) => {
          const active = mode === m.key;
          return (
            <button
              key={m.key}
              type="button"
              aria-pressed={active}
              onClick={() => selectMode(m.key)}
              style={{
                border: 0,
                cursor: "pointer",
                padding: "6px 10px",
                borderRadius: 9999,
                fontFamily: "inherit",
                fontSize: "inherit",
                fontWeight: active ? 600 : 500,
                color: active ? "#111827" : "#4b5563",
                background: active ? "#ffffff" : "transparent",
                boxShadow: active ? "0 1px 2px rgba(0, 0, 0, 0.1)" : "none",
                whiteSpace: "nowrap",
              }}
            >
              {m.label}
            </button>
          );
        })}
      </div>
    </>
  );
}
