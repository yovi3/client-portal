import { useCallback, useEffect, useRef, useState } from "react";
import { Ban, Check, ChevronRight, CheckCircle2, Circle, Clock, Copy, Download, FileDown, FileUp, Loader2, ScanText } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { useDocumentTemplates } from "@/lib/documentTemplates";
import { formatBytes, formatCount, middleTruncate, parseIsoDate } from "@/lib/format";
import { formatDeliveryError } from "@/lib/texting";
import ReadingDialog from "./ReadingDialog";
import ReadingStatus from "./ReadingStatus";

// Documents in a conversation (tasks 1.8 to 1.10), as a quiet list: each request or
// send shows only what it is, who it's from or to, and where it stands. Clicking one
// opens the details: each file, when the link was opened, the expiry, the actions
// (copy link, extend, turn off) and the full history.

const when = (iso) => parseIsoDate(iso)?.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) || "";
const day = (iso) => parseIsoDate(iso)?.toLocaleDateString([], { month: "short", day: "numeric" }) || "";

const PILL = {
  waiting: "bg-warning/15 text-warning",
  partly: "bg-warning/15 text-warning",
  complete: "bg-success/15 text-success",
  expired: "bg-muted text-muted-foreground",
  revoked: "bg-muted text-muted-foreground",
};
const LABEL_REQUEST = { waiting: "Waiting", partly: "Partly received", complete: "All received", expired: "Expired", revoked: "Turned off" };
const LABEL_SEND = { waiting: "Not downloaded", partly: "Partly downloaded", complete: "Downloaded", expired: "Expired", revoked: "Turned off" };
const EVENT_LABEL = {
  sent: "Sent",
  opened: "Opened",
  opened_expired: "Opened after it expired",
  opened_revoked: "Opened after it was turned off",
  uploaded: "Uploaded",
  completed: "Everything received",
  downloaded: "Downloaded by staff",
  recipient_downloaded: "Downloaded by them",
  extended: "Extended",
  revoked: "Turned off",
  viewed: "Viewed by staff",
  read: "Read by AI",
  read_failed: "AI couldn't read it",
  confirmed: "Values checked",
};
const BEING_READ = ["queued", "reading"];

export default function FileRequestsPanel({ conversationId, refreshKey, contactName }) {
  const [requests, setRequests] = useState(null);
  const [openReading, setOpenReading] = useState(null);
  const { reading_on: readingOn, templates } = useDocumentTemplates();

  const load = useCallback(async () => {
    const res = await apiFetch(`/conversations/${conversationId}/file-requests`);
    setRequests(res.ok ? await res.json() : []);
  }, [conversationId]);

  useEffect(() => { load(); }, [load, refreshKey]);

  // While AI is reading something, look again every few seconds until it's done.
  useEffect(() => {
    if (!requests?.some((r) => r.items.some((i) => BEING_READ.includes(i.reading?.status)))) return;
    const timer = setTimeout(load, 4000);
    return () => clearTimeout(timer);
  }, [requests, load]);

  if (requests === null) return <p className="p-4 text-sm text-muted-foreground">Loading…</p>;
  if (requests.length === 0) {
    return (
      <p className="p-4 text-sm text-muted-foreground">
        No documents yet. Use Request or Send above to start.
      </p>
    );
  }
  return (
    <>
      <ul className="space-y-2 p-3" aria-label="Documents">
        {requests.map((r) => (
          <RequestCard key={r.id} req={r} contactName={contactName} onChanged={load}
            templates={templates} readingOn={readingOn} onOpenReading={setOpenReading} />
        ))}
      </ul>
      <ReadingDialog readingId={openReading} readingOn={readingOn} onClose={() => setOpenReading(null)} onChanged={load} />
    </>
  );
}

function RequestCard({ req, contactName, onChanged, templates, readingOn, onOpenReading }) {
  const [open, setOpen] = useState(false);
  const [showTrail, setShowTrail] = useState(false);
  const [copied, setCopied] = useState(false);
  const [confirmRevoke, setConfirmRevoke] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const copyTimerRef = useRef(null);
  const sent = req.direction === "send";
  const who = contactName || "them";
  const label = (sent ? LABEL_SEND : LABEL_REQUEST)[req.state] || req.state;
  const what = sent ? req.files.map((f) => f.original_name) : req.items.map((i) => i.name);
  const done = sent ? req.files.filter((f) => f.download_count > 0).length : req.items.filter((i) => i.received_at).length;
  const total = sent ? req.files.length : req.items.length;
  const toCheck = req.items.filter((i) => i.reading?.status === "ready").length;
  const live = ["waiting", "partly", "complete"].includes(req.state);

  useEffect(() => () => clearTimeout(copyTimerRef.current), []);

  const act = async (path, body, message) => {
    const res = await apiFetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) return toast.error(typeof data.detail === "string" ? data.detail : "That didn't work.");
    toast.success(message);
    onChanged();
  };

  const copyLink = () => {
    navigator.clipboard.writeText(req.link).then(() => {
      setCopied(true);
      clearTimeout(copyTimerRef.current);
      copyTimerRef.current = setTimeout(() => setCopied(false), 1600);
      toast.success("Link copied");
    });
  };

  const revokeLink = async () => {
    setRevoking(true);
    try {
      await act(`/file-requests/${req.id}/revoke`, null, "Link turned off");
      setConfirmRevoke(false);
    } finally {
      setRevoking(false);
    }
  };

  return (
    <li className="rounded-lg border border-border bg-card">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="flex w-full items-start gap-2.5 rounded-lg p-3 text-left hover:bg-muted/40">
        {sent ? <FileDown className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden /> : <FileUp className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden />}
        <span className="min-w-0 flex-1">
          <span className="flex items-start justify-between gap-2">
            <span className="min-w-0 flex-1 text-sm font-semibold [overflow-wrap:anywhere]">{sent ? `Sent to ${who}` : `Requested from ${who}`}</span>
            <span className={`shrink-0 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${PILL[req.state] || PILL.waiting}`}>{label}</span>
          </span>
          <span className="mt-1 block truncate text-sm text-muted-foreground" title={what.join(", ")}>
            {what.length > 2 ? `${what.slice(0, 2).join(", ")} +${what.length - 2} more` : what.join(", ")}
          </span>
          <span className="mt-0.5 block text-xs text-muted-foreground">
            {total > 1 ? `${formatCount(done)} of ${formatCount(total)} ${sent ? "downloaded" : "received"}. ` : ""}{day(req.created_at)}{req.created_by ? `, by ${req.created_by}` : ""}
          </span>
          {toCheck > 0 && (
            <span className="mt-1.5 inline-flex items-center gap-1 rounded-full bg-warning/15 px-2 py-0.5 text-xs font-medium text-warning">
              <ScanText className="h-3 w-3 shrink-0" aria-hidden /> {toCheck === 1 ? "1 document to check" : `${formatCount(toCheck)} documents to check`}
            </span>
          )}
        </span>
        <ChevronRight
          className={`mt-0.5 h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-150 ease-[var(--ease-out)] ${open ? "rotate-90" : "rtl:rotate-180"}`}
          aria-hidden
        />
      </button>

      {open && (
        <div className="space-y-3 border-t border-border px-3 pb-3 pt-2.5 text-sm">
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 text-xs">
            <dt className="text-muted-foreground">Sent</dt>
            <dd className="min-w-0 [overflow-wrap:anywhere]">
              {when(req.created_at) || "—"}
              {req.sent_status === "failed" && (
                <span className="mt-0.5 block text-destructive">{formatDeliveryError(req.sent_error)}</span>
              )}
            </dd>
            <dt className="text-muted-foreground">Opened</dt>
            <dd className="min-w-0 [overflow-wrap:anywhere]">{req.open_count ? `${formatCount(req.open_count)} ${req.open_count === 1 ? "time" : "times"}${when(req.last_opened_at) ? `, last ${when(req.last_opened_at)}` : ""}` : "Not yet"}</dd>
            <dt className="text-muted-foreground">{req.state === "revoked" ? "Turned off" : req.state === "expired" ? "Expired" : "Expires"}</dt>
            <dd className="min-w-0 [overflow-wrap:anywhere]">{(req.state === "revoked" ? when(req.revoked_at) : day(req.expires_at)) || "—"}</dd>
          </dl>

          {sent ? (
            <ul className="space-y-1">
              {req.files.map((f) => (
                <li key={f.id} className="min-w-0 text-xs">
                  <a href={`${API_BASE_URL}/request-files/${f.id}/download`} title={f.original_name} className="flex max-w-full items-start gap-1.5 font-medium text-primary hover:underline">
                    <Download className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                    <span className="min-w-0 [overflow-wrap:anywhere]">{middleTruncate(f.original_name)}</span>
                  </a>
                  <span className="block ps-[1.125rem] text-muted-foreground">
                    {formatBytes(f.size_bytes)}. {f.download_count ? `Downloaded by them ${formatCount(f.download_count)} ${f.download_count === 1 ? "time" : "times"}${when(f.last_downloaded_at) ? `, last ${when(f.last_downloaded_at)}` : ""}` : "Not downloaded by them yet"}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <ul className="space-y-1.5">
              {req.items.map((item) => (
                <li key={item.id} className="min-w-0">
                  <p className="flex items-start gap-1.5">
                    {item.received_at ? <CheckCircle2 className="mt-[0.2rem] h-3.5 w-3.5 shrink-0 text-success" /> : <Circle className="mt-[0.2rem] h-3.5 w-3.5 shrink-0 text-muted-foreground" />}
                    <span className={`min-w-0 [overflow-wrap:anywhere] ${item.received_at ? "" : "text-muted-foreground"}`}>{item.name}</span>
                  </p>
                  {item.files.map((f) => {
                    const uploaded = when(f.uploaded_at);
                    return (
                      <a key={f.id} href={`${API_BASE_URL}/request-files/${f.id}/download`} title={f.original_name} onClick={() => setTimeout(onChanged, 1500)}
                        className="ms-5 mt-0.5 flex max-w-full items-start gap-1.5 text-xs text-primary hover:underline">
                        <Download className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                        <span className="min-w-0 [overflow-wrap:anywhere]">
                          {middleTruncate(f.original_name)}{" "}
                          <span className="whitespace-nowrap text-muted-foreground">({formatBytes(f.size_bytes)}{uploaded ? `, ${uploaded}` : ""})</span>
                        </span>
                      </a>
                    );
                  })}
                  <ReadingStatus item={item} templates={templates} readingOn={readingOn} onOpen={onOpenReading} onChanged={onChanged} />
                </li>
              ))}
            </ul>
          )}

          <div className="flex flex-wrap gap-1">
            {live && (
              <Button size="sm" variant="ghost" className="h-7 px-2" onClick={copyLink}>
                <span className="relative h-3.5 w-3.5 shrink-0" aria-hidden>
                  <Copy className={`absolute inset-0 h-3.5 w-3.5 transition-[opacity,transform,filter] duration-150 ease-[var(--ease-out)] ${copied ? "scale-75 opacity-0 blur-[2px]" : "scale-100 opacity-100 blur-0"}`} />
                  <Check className={`absolute inset-0 h-3.5 w-3.5 text-success transition-[opacity,transform,filter] duration-150 ease-[var(--ease-out)] ${copied ? "scale-100 opacity-100 blur-0" : "scale-75 opacity-0 blur-[2px]"}`} />
                </span>
                <span className="inline-grid">
                  <span className={`col-start-1 row-start-1 transition-[opacity,filter] duration-150 ease-[var(--ease-out)] ${copied ? "opacity-0 blur-[2px]" : "opacity-100 blur-0"}`}>Copy link</span>
                  <span className={`col-start-1 row-start-1 text-success transition-[opacity,filter] duration-150 ease-[var(--ease-out)] ${copied ? "opacity-100 blur-0" : "opacity-0 blur-[2px]"}`} aria-live="polite">{copied ? "Copied" : ""}</span>
                </span>
              </Button>
            )}
            {req.state !== "revoked" && (
              <Button size="sm" variant="ghost" className="h-7 px-2" onClick={() => act(`/file-requests/${req.id}/extend`, { days: 7 }, "Link extended by 7 days")}>
                <Clock className="h-3.5 w-3.5" /> Extend 7 days
              </Button>
            )}
            {req.state !== "revoked" && (
              <Button size="sm" variant="ghost" className="h-7 px-2 text-destructive hover:text-destructive" onClick={() => setConfirmRevoke(true)}>
                <Ban className="h-3.5 w-3.5" /> Turn off link
              </Button>
            )}
          </div>

          <button type="button" onClick={() => setShowTrail((s) => !s)} className="text-xs font-medium text-primary hover:underline" aria-expanded={showTrail}>
            {showTrail ? "Hide full history" : "Show full history"}
          </button>
          {showTrail && (
            <ol className="space-y-0.5 border-l border-border pl-3 text-xs">
              {req.events.map((e, idx) => (
                <li key={idx}>
                  <time className="text-muted-foreground">{when(e.at)}</time>{" "}
                  <span className="font-medium">{EVENT_LABEL[e.kind] || e.kind}</span>
                  {e.who ? ` by ${e.who}` : ""}{e.detail ? `: ${e.detail}` : ""}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
      <Dialog open={confirmRevoke} onOpenChange={(o) => !revoking && setConfirmRevoke(o)}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle>Turn off this link?</DialogTitle>
            <DialogDescription>
              It stops working right away and can't be turned back on. You can still send a new one.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" disabled={revoking} onClick={() => setConfirmRevoke(false)}>Cancel</Button>
            <Button variant="destructive" disabled={revoking} onClick={revokeLink}>
              {revoking && <Loader2 className="h-4 w-4 animate-spin" />} Turn off link
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </li>
  );
}
