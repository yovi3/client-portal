import { createContext, useContext, useEffect, useId, useMemo, useRef, useState } from "react";

// Tooltip group with warm-up / skip-delay: the first tooltip waits briefly to avoid
// accidental flashes; moving straight to an adjacent tooltip opens it instantly with
// no delay and no entrance animation. Touch taps are ignored so tooltips never stick.

const TooltipGroupContext = createContext(null);

export function TooltipGroup({ delay = 350, grace = 400, children }) {
  const openCountRef = useRef(0);
  const lastClosedAtRef = useRef(0);

  const api = useMemo(
    () => ({
      delay,
      isWarm: () => openCountRef.current > 0 || Date.now() - lastClosedAtRef.current < grace,
      onOpen: () => {
        openCountRef.current += 1;
      },
      onClose: () => {
        openCountRef.current = Math.max(0, openCountRef.current - 1);
        lastClosedAtRef.current = Date.now();
      },
    }),
    [delay, grace],
  );

  return <TooltipGroupContext.Provider value={api}>{children}</TooltipGroupContext.Provider>;
}

const POSITION = {
  bottom: "top-full mt-1.5",
  top: "bottom-full mb-1.5",
};
const ALIGN = {
  center: "left-1/2 -translate-x-1/2",
  start: "left-0",
  end: "right-0",
};
const ORIGIN = {
  bottom: { center: "origin-top", start: "origin-top-left", end: "origin-top-right" },
  top: { center: "origin-bottom", start: "origin-bottom-left", end: "origin-bottom-right" },
};

export function Tooltip({ label, side = "bottom", align = "center", children }) {
  const group = useContext(TooltipGroupContext);
  const tipId = useId();
  const [open, setOpen] = useState(false);
  const [instant, setInstant] = useState(false);
  const timerRef = useRef(null);
  const wasOpenRef = useRef(false);

  const clearTimer = () => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  };

  const show = () => {
    clearTimer();
    if (wasOpenRef.current) return;
    if (group?.isWarm()) {
      wasOpenRef.current = true;
      group.onOpen();
      setInstant(true);
      setOpen(true);
      return;
    }
    const wait = group?.delay ?? 350;
    timerRef.current = setTimeout(() => {
      timerRef.current = null;
      wasOpenRef.current = true;
      group?.onOpen();
      setInstant(false);
      setOpen(true);
    }, wait);
  };

  const hide = () => {
    clearTimer();
    if (wasOpenRef.current) {
      wasOpenRef.current = false;
      group?.onClose();
    }
    setOpen(false);
  };

  useEffect(() => () => {
    clearTimer();
    if (wasOpenRef.current) {
      wasOpenRef.current = false;
      group?.onClose();
    }
  }, [group]);

  return (
    <span
      className="relative inline-flex"
      onPointerEnter={(e) => { if (e.pointerType !== "touch") show(); }}
      onPointerLeave={hide}
      onFocusCapture={(e) => { if (e.target.matches?.(":focus-visible")) show(); }}
      onBlurCapture={hide}
      onKeyDownCapture={(e) => { if (e.key === "Escape") hide(); }}
    >
      {children}
      <span
        id={tipId}
        role="tooltip"
        aria-hidden={!open}
        data-instant={instant ? "" : undefined}
        className={`pointer-events-none absolute z-30 whitespace-nowrap rounded-md bg-bar px-2 py-1 text-xs font-medium text-white shadow-md dark:border dark:border-border ${POSITION[side]} ${ALIGN[align]} ${ORIGIN[side][align]} ${
          instant ? "transition-none" : "transition-[transform,opacity] duration-[125ms] ease-[var(--ease-out)]"
        } ${open ? "scale-100 opacity-100" : "scale-[0.97] opacity-0"}`}
      >
        {label}
      </span>
    </span>
  );
}
