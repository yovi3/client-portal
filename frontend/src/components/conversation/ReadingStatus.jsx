import { useState } from "react";
import { AlertCircle, Loader2, ScanText } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { startReading } from "@/lib/documentTemplates";

// Where AI's reading of one requested document stands, under its files: being read,
// to check, checked, or not read. Shows nothing when there is nothing to say.

export default function ReadingStatus({ item, templates, readingOn, onOpen, onChanged }) {
  const [busy, setBusy] = useState(false);
  const reading = item.reading;
  // Only documents with something for AI to find can be read.
  const readable = templates.filter((t) => t.reads);

  const read = async (templateKey) => {
    setBusy(true);
    try {
      if (await startReading(item.id, templateKey)) await onChanged();
    } catch {
      toast.error("The server couldn't be reached. Try again.");
    } finally {
      setBusy(false);
    }
  };

  if (!item.files.length) return null;

  if (!reading) {
    if (!readingOn || !readable.length) return null;
    if (readable.some((t) => t.key === item.template_key)) {
      return (
        <Button size="sm" variant="ghost" className="ml-3 h-7 px-2" disabled={busy} onClick={() => read()}>
          <ScanText className="h-3.5 w-3.5" /> Read with AI
        </Button>
      );
    }
    return (
      <label className="ml-5 mt-1 flex items-center gap-1.5 text-xs text-muted-foreground">
        <ScanText className="h-3.5 w-3.5 shrink-0" aria-hidden />
        <span className="sr-only">Read {item.name} with AI as</span>
        <select value="" disabled={busy} onChange={(e) => e.target.value && read(e.target.value)}
          className="h-7 min-w-0 rounded-md border border-input bg-card px-1.5 text-xs text-foreground focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50">
          <option value="">Read with AI as…</option>
          {readable.map((t) => <option key={t.key} value={t.key}>{t.name}</option>)}
        </select>
      </label>
    );
  }

  if (reading.status === "queued" || reading.status === "reading") {
    return (
      <p className="ml-5 mt-1 flex items-center gap-1.5 text-xs text-muted-foreground" role="status">
        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> {reading.status === "queued" ? "AI will read this in a moment" : "AI is reading this"}
      </p>
    );
  }

  if (reading.status === "failed") {
    return (
      <div className="ms-5 mt-1 min-w-0 text-xs">
        <p className="flex items-start gap-1.5 text-destructive">
          <AlertCircle className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
          <span className="min-w-0 [overflow-wrap:anywhere]">{reading.error || "AI couldn't read this."}</span>
        </p>
        {readingOn && (
          <button type="button" disabled={busy} onClick={() => read()} className="ms-5 mt-0.5 font-medium text-primary hover:underline">Try again</button>
        )}
      </div>
    );
  }

  const problem = reading.matches === false ? "May be the wrong document" : reading.readable === false ? "Hard to read" : null;
  if (reading.status === "ready") {
    return (
      <div className="ml-5 mt-1.5 space-y-1">
        {problem && <p className="flex items-center gap-1.5 text-xs text-warning"><AlertCircle className="h-3.5 w-3.5" aria-hidden /> {problem}</p>}
        <Button size="sm" variant="outline" className="h-7 px-2" onClick={() => onOpen(reading.id)}>
          <ScanText className="h-3.5 w-3.5" /> Check what AI found
        </Button>
      </div>
    );
  }
  return (
    <p className="ml-5 mt-1 text-xs text-muted-foreground">
      Checked{reading.confirmed_by ? ` by ${reading.confirmed_by}` : ""}.{" "}
      <button type="button" onClick={() => onOpen(reading.id)} className="font-medium text-primary hover:underline">View details</button>
    </p>
  );
}
