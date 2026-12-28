import { useEffect, useMemo, useState } from "react";
import { AlertCircle, Copy, FlaskConical, Loader2, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { startReading } from "@/lib/documentTemplates";

// Check what AI found: the document on the left, its values on the right. Each value
// says where in the document it came from; clicking that shows the page. Nothing counts
// until someone here confirms it.

const noteClass = "flex items-start gap-1.5 text-xs text-warning";

export default function ReadingDialog({ readingId, readingOn, onClose, onChanged }) {
  const [reading, setReading] = useState(null);
  const [values, setValues] = useState({});
  const [place, setPlace] = useState({ fileId: null, page: 1 });
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setReading(null); setValues({}); setError(null);
    if (!readingId) return;
    let cancelled = false;
    apiFetch(`/document-readings/${readingId}`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error())))
      .then((data) => {
        if (cancelled) return;
        setReading(data);
        setValues(Object.fromEntries(data.fields.map((f) => [f.key, f.value || ""])));
        setPlace({ fileId: data.files[0]?.id ?? null, page: 1 });
      })
      .catch(() => { if (!cancelled) setError("This reading couldn't be loaded. Close this and try again."); });
    return () => { cancelled = true; };
  }, [readingId]);

  const changed = useMemo(
    () => !!reading && reading.fields.some((f) => (values[f.key] || "").trim() !== (f.value || "")),
    [reading, values],
  );
  const confirmed = reading?.status === "confirmed";

  const close = () => {
    if (changed && !window.confirm("Close without saving your changes?")) return;
    onClose();
  };

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const res = await apiFetch(`/document-readings/${reading.id}/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ values }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) return setError(typeof data.detail === "string" ? data.detail : "That didn't save. Try again.");
      toast.success(confirmed ? "Changes saved" : `${reading.item_name} confirmed`);
      onChanged();
      onClose();
    } catch {
      setError("The server couldn't be reached. Try again.");
    } finally {
      setSaving(false);
    }
  };

  const readAgain = async () => {
    if (changed && !window.confirm("Read it again? Your changes here won't be saved.")) return;
    setSaving(true);
    try {
      if (await startReading(reading.item_id)) { onChanged(); onClose(); }
    } catch {
      setError("The server couldn't be reached. Try again.");
    } finally {
      setSaving(false);
    }
  };

  const copyAll = () => {
    const text = reading.fields.filter((f) => values[f.key]).map((f) => `${f.label}: ${values[f.key]}`).join("\n");
    navigator.clipboard.writeText(text).then(() => toast.success("Values copied"), () => toast.error("The values couldn't be copied."));
  };

  return (
    <Dialog open={!!readingId} onOpenChange={(o) => !o && close()}>
      <DialogContent className="flex h-[92vh] flex-col gap-0 p-0 sm:max-w-[min(76rem,calc(100%-3rem))]">
        <DialogHeader className="shrink-0 border-b border-border px-5 py-3 pr-12">
          <DialogTitle>{reading?.item_name || "Document"}</DialogTitle>
          <DialogDescription>
            {confirmed
              ? `Checked${reading.confirmed_by ? ` by ${reading.confirmed_by}` : ""}. You can still correct it.`
              : "Compare each value with the document, fix what's wrong, then confirm."}
          </DialogDescription>
        </DialogHeader>

        {!reading ? (
          <div className="flex flex-1 items-center justify-center p-6 text-sm text-muted-foreground">
            {error ? <p role="alert" className="text-destructive">{error}</p> : <Loader2 className="h-5 w-5 animate-spin" aria-label="Loading" />}
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col md:flex-row">
            <DocumentView files={reading.files} place={place} onPlace={setPlace} />

            <div className="flex min-h-0 flex-1 flex-col md:w-[26rem] md:flex-none md:border-l md:border-border">
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4">
                {reading.made_up && (
                  <p className="flex items-start gap-2 rounded-md bg-warning/15 px-3 py-2 text-sm text-warning">
                    <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> Test reader: these values are made up, not read from the document.
                  </p>
                )}
                {reading.matches === false && (
                  <p className="flex items-start gap-2 rounded-md bg-warning/15 px-3 py-2 text-sm text-warning">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> This may not be the document you asked for ({reading.template_name}).
                  </p>
                )}
                {reading.readable === false && (
                  <p className="flex items-start gap-2 rounded-md bg-warning/15 px-3 py-2 text-sm text-warning">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> Parts of it are hard to read. A clearer photo may help.
                  </p>
                )}
                {reading.note && <p className="text-sm text-muted-foreground">{reading.note}</p>}

                {reading.fields.map((f) => (
                  <Field key={f.key} field={f} value={values[f.key] ?? ""}
                    onChange={(v) => setValues((prev) => ({ ...prev, [f.key]: v }))}
                    onShow={() => setPlace({ fileId: f.file_id, page: f.page || 1 })} />
                ))}
              </div>

              <div className="shrink-0 space-y-2 border-t border-border px-5 py-3">
                {error && <p role="alert" className="flex items-center gap-2 text-sm text-destructive"><AlertCircle className="h-4 w-4 shrink-0" /> {error}</p>}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex gap-1">
                    <Button size="sm" variant="ghost" className="px-2" onClick={copyAll}><Copy className="h-3.5 w-3.5" /> Copy all</Button>
                    {readingOn && <Button size="sm" variant="ghost" className="px-2" disabled={saving} onClick={readAgain}><RefreshCw className="h-3.5 w-3.5" /> Read again</Button>}
                  </div>
                  <Button onClick={save} disabled={saving || (confirmed && !changed)}>
                    {saving && <Loader2 className="h-4 w-4 animate-spin" />} {confirmed ? "Save changes" : "Confirm"}
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">Read by {reading.reader_name}{reading.model ? ` (${reading.model})` : ""}. Confirming doesn't change the lead or LeadBase.</p>
              </div>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function Field({ field: f, value, onChange, onShow }) {
  const id = `reading_${f.key}`;
  const untouched = value.trim() === (f.value || "");
  const corrected = !!f.ai_value && value.trim() !== f.ai_value;
  return (
    <div className="space-y-1">
      <Label htmlFor={id}>{f.label}</Label>
      {f.type === "long_text" ? (
        <textarea id={id} value={value} onChange={(e) => onChange(e.target.value)} rows={3} maxLength={2000}
          className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50" />
      ) : (
        <Input id={id} value={value} onChange={(e) => onChange(e.target.value)} maxLength={2000} placeholder={f.type === "date" ? "MM/DD/YYYY" : undefined} />
      )}
      {untouched && f.warnings.map((w) => <p key={w} className={noteClass}><AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden /> {w}</p>)}
      {untouched && f.unclear && <p className={noteClass}><AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden /> AI isn't sure about this one.</p>}
      {!f.ai_value && !value && <p className="text-xs text-muted-foreground">Not found in the document.</p>}
      {corrected && <p className="text-xs text-muted-foreground">AI read: {f.ai_value}</p>}
      {f.file_id && f.quote && (
        <button type="button" onClick={onShow} className="block max-w-full truncate text-left text-xs text-primary hover:underline" title={f.quote}>
          {f.page ? `Page ${f.page}: ` : ""}“{f.quote}”
        </button>
      )}
    </div>
  );
}

// The file itself. Fetched with the sign-in cookie and shown from memory.
function DocumentView({ files, place, onPlace }) {
  const [shown, setShown] = useState({ fileId: null, url: null, type: "", error: null });
  const file = files.find((f) => f.id === place.fileId);

  useEffect(() => {
    if (!place.fileId) return;
    let cancelled = false;
    let url = null;
    setShown({ fileId: null, url: null, type: "", error: null });
    apiFetch(`/request-files/${place.fileId}/preview`)
      .then(async (res) => {
        if (!res.ok) {
          const data = await res.json().catch(() => ({}));
          throw new Error(typeof data.detail === "string" ? data.detail : "The document couldn't be loaded.");
        }
        return res.blob();
      })
      .then((blob) => {
        if (cancelled) return;
        url = URL.createObjectURL(blob);
        setShown({ fileId: place.fileId, url, type: blob.type, error: null });
      })
      .catch((e) => { if (!cancelled) setShown({ fileId: place.fileId, url: null, type: "", error: e.message }); });
    return () => { cancelled = true; if (url) URL.revokeObjectURL(url); };
  }, [place.fileId]);

  return (
    <div className="flex h-[38vh] shrink-0 flex-col border-b border-border bg-muted/40 md:h-auto md:min-w-0 md:flex-1 md:shrink md:border-b-0">
      {files.length > 1 && (
        <div className="flex shrink-0 gap-1 overflow-x-auto border-b border-border px-3 py-2" role="group" aria-label="Files">
          {files.map((f) => (
            <button key={f.id} type="button" aria-pressed={f.id === place.fileId} onClick={() => onPlace({ fileId: f.id, page: 1 })}
              className={`max-w-48 shrink-0 truncate rounded-md px-2.5 py-1 text-xs ${f.id === place.fileId ? "bg-accent font-semibold text-ink" : "text-muted-foreground hover:bg-muted"}`}>
              {f.name}
            </button>
          ))}
        </div>
      )}
      <div className="flex min-h-0 flex-1 items-center justify-center overflow-auto">
        {shown.error ? (
          <p className="p-6 text-center text-sm text-muted-foreground">
            {shown.error}{" "}
            <a href={`${API_BASE_URL}/request-files/${place.fileId}/download`} className="font-medium text-primary hover:underline">Download</a>
          </p>
        ) : !shown.url ? (
          <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" aria-label="Loading the document" />
        ) : shown.type === "application/pdf" ? (
          <iframe key={`${shown.fileId}-${place.page}`} title={file?.name || "Document"} src={`${shown.url}#page=${place.page}&navpanes=0`} className="h-full w-full" />
        ) : (
          <img src={shown.url} alt={file?.name || "Document"} className="max-h-full max-w-full object-contain p-3" />
        )}
      </div>
    </div>
  );
}
