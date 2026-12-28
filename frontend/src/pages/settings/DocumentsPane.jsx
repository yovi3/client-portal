import { useEffect, useState } from "react";
import { AlertCircle, ArrowDown, ArrowUp, Loader2, Pencil, Plus, ScanText, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { selectClass } from "@/components/settings/helpers";
import { PaneLoading, SettingsSection } from "@/components/settings/parts";
import { apiFetch } from "@/lib/api";

// Settings → Documents (admins): the firm's list of documents to ask leads for. The same
// list is the choices in Request documents and the templates AI reads with: the fields are
// what AI finds in a document. A document without fields is asked for but not read.

const TYPES = [
  { key: "text", label: "Text" },
  { key: "long_text", label: "Longer text" },
  { key: "date", label: "Date" },
  { key: "vin", label: "VIN" },
];
const LEAD = [
  { key: "", label: "Don't compare" },
  { key: "name", label: "Lead's full name" },
  { key: "first_name", label: "Lead's first name" },
  { key: "last_name", label: "Lead's last name" },
];

const detail = async (res, fallback) => {
  const data = await res.json().catch(() => ({}));
  return typeof data.detail === "string" ? data.detail : fallback;
};

const move = (list, from, to) => {
  if (to < 0 || to >= list.length) return list;
  const next = [...list];
  const [it] = next.splice(from, 1);
  next.splice(to, 0, it);
  return next;
};

export default function DocumentsPane() {
  const [types, setTypes] = useState(null);
  const [failed, setFailed] = useState(false);
  const [editing, setEditing] = useState(null); // a document, or {} for a new one
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiFetch("/document-types")
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error())))
      .then(setTypes)
      .catch(() => setFailed(true));
  }, []);

  const reorder = async (from, to) => {
    const next = move(types, from, to);
    if (next === types) return;
    const previous = types;
    setTypes(next); // show it right away
    setBusy(true);
    try {
      const res = await apiFetch("/document-type-order", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keys: next.map((t) => t.key) }),
      });
      if (!res.ok) {
        setTypes(previous);
        return toast.error(await detail(res, "The order didn't save. Try again."));
      }
      setTypes(await res.json());
    } catch {
      setTypes(previous);
      toast.error("The order didn't save. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const remove = async (t) => {
    if (!window.confirm(`Remove ${t.name} from the list? Staff can't choose it in new requests. Documents already asked for keep their name, files and what AI found.`)) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/document-types/${encodeURIComponent(t.key)}`, { method: "DELETE" });
      if (!res.ok) return toast.error(await detail(res, "That didn't save. Try again."));
      setTypes((prev) => prev.filter((x) => x.key !== t.key));
      toast.success(`${t.name} removed`);
    } catch {
      toast.error("That didn't save. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const saved = (t, isNew) => {
    setTypes((prev) => (isNew ? [...prev, t] : prev.map((x) => (x.key === t.key ? t : x))));
    setEditing(null);
    toast.success(isNew ? `${t.name} added` : "Saved");
  };

  if (failed) return <p className="text-sm text-destructive">The list couldn't be loaded. Reload the page to try again.</p>;
  if (!types) return <PaneLoading rows={5} />;

  const readCount = types.filter((t) => t.fields.length > 0).length;

  return (
    <SettingsSection
      id="doc-types"
      title="Documents to ask for"
      description={types.length
        ? `${types.length} on the list, ${readCount} read by AI. Staff see them in this order in Request documents.`
        : "No documents yet. Staff can still type any document by name."}
      action={
        <Button size="sm" variant="outline" onClick={() => setEditing({})} disabled={busy}>
          <Plus className="h-4 w-4" /> Add document
        </Button>
      }
    >
      {types.length > 0 && (
        <ul className="divide-y divide-border overflow-hidden rounded-lg border border-border bg-card">
          {types.map((t, i) => (
            <li key={t.key} className="flex items-center gap-2 px-3 py-2.5 transition-colors hover:bg-muted/40">
              <div className="flex flex-col">
                <button type="button" aria-label={`Move ${t.name} up`} disabled={busy || i === 0} onClick={() => reorder(i, i - 1)}
                  className="rounded p-0.5 text-muted-foreground hover:text-foreground disabled:invisible">
                  <ArrowUp className="h-3.5 w-3.5" />
                </button>
                <button type="button" aria-label={`Move ${t.name} down`} disabled={busy || i === types.length - 1} onClick={() => reorder(i, i + 1)}
                  className="rounded p-0.5 text-muted-foreground hover:text-foreground disabled:invisible">
                  <ArrowDown className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="min-w-0 flex-1">
                <p className="flex items-center gap-1.5 text-sm font-medium">
                  {t.fields.length > 0 && <ScanText className="h-3.5 w-3.5 shrink-0 text-primary" aria-label="Read by AI" />}
                  {t.name}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {t.fields.length ? `${t.fields.length} fields: ${t.fields.map((f) => f.label).join(", ")}` : "Not read by AI"}
                </p>
              </div>
              <Button size="sm" variant="ghost" className="h-8 px-2" onClick={() => setEditing(t)} disabled={busy} aria-label={`Edit ${t.name}`}>
                <Pencil className="h-3.5 w-3.5" /> Edit
              </Button>
              <Button size="sm" variant="ghost" className="h-8 px-2 text-muted-foreground hover:text-destructive" onClick={() => remove(t)} disabled={busy} aria-label={`Remove ${t.name}`}>
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </li>
          ))}
        </ul>
      )}
      {editing && <DocumentTypeEditor type={editing} onClose={() => setEditing(null)} onSaved={saved} />}
    </SettingsSection>
  );
}

function DocumentTypeEditor({ type, onClose, onSaved }) {
  const isNew = !type.key;
  const [name, setName] = useState(type.name || "");
  const [otherNames, setOtherNames] = useState((type.also_called || []).join(", "));
  const [description, setDescription] = useState(type.description || "");
  // _id: a key for React only; field keys come from the server and never change.
  const [fields, setFields] = useState(() => (type.fields || []).map((f, i) => ({ ...f, lead: f.lead || "", _id: `f${i}` })));
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [nextId, setNextId] = useState(fields.length);

  const change = (id, patch) => setFields((prev) => prev.map((f) => (f._id === id ? { ...f, ...patch } : f)));
  const addField = () => {
    setFields((prev) => [...prev, { _id: `n${nextId}`, label: "", type: "text", hint: "", lead: "", must_be_future: false, example: "" }]);
    setNextId((n) => n + 1);
  };

  const save = async () => {
    if (!name.trim()) return setError("Give the document a name.");
    if (fields.some((f) => !f.label.trim())) return setError("Every field needs a name, or remove the empty one.");
    setSaving(true);
    setError(null);
    const body = {
      name: name.trim(),
      description: description.trim(),
      also_called: otherNames.split(",").map((n) => n.trim()).filter(Boolean),
      fields: fields.map((f) => ({
        key: f.key || null, label: f.label, type: f.type, hint: f.hint || "", example: f.example || "",
        lead: f.lead || null, must_be_future: f.type === "date" && !!f.must_be_future,
      })),
    };
    try {
      const res = await apiFetch(isNew ? "/document-types" : `/document-types/${encodeURIComponent(type.key)}`, {
        method: isNew ? "POST" : "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) return setError(await detail(res, "That didn't save. Try again."));
      onSaved(await res.json(), isNew);
    } catch {
      setError("The server couldn't be reached. Try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{isNew ? "Add a document" : `Edit ${type.name}`}</DialogTitle>
          <DialogDescription>
            {isNew ? "It appears in Request documents right away." : "Changes apply to documents read from now on. What AI already found stays as it is."}
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="dt_name">Name</Label>
              <Input id="dt_name" value={name} onChange={(e) => setName(e.target.value)} maxLength={100} placeholder="Medical records" autoFocus />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="dt_other">Other names staff type (optional)</Label>
              <Input id="dt_other" value={otherNames} onChange={(e) => setOtherNames(e.target.value)} placeholder="Doctor's records, hospital records" />
            </div>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="dt_desc">What it is, for AI (optional)</Label>
            <Textarea id="dt_desc" value={description} onChange={(e) => setDescription(e.target.value)} maxLength={500} rows={2}
              placeholder="Records from a doctor or hospital visit after the accident." />
            <p className="text-xs text-muted-foreground">AI uses this to tell whether a lead uploaded the right document.</p>
          </div>

          <div className="space-y-2">
            <div>
              <p className="text-sm font-medium">What AI finds in it</p>
              <p className="text-xs text-muted-foreground">Leave this empty to ask for the document without reading it.</p>
            </div>
            {fields.map((f, i) => (
              <div key={f._id} className="space-y-2 rounded-lg border border-border p-3">
                <div className="flex items-end gap-2">
                  <div className="min-w-0 flex-1 space-y-1">
                    <Label htmlFor={`${f._id}_label`} className="text-xs">Field</Label>
                    <Input id={`${f._id}_label`} value={f.label} onChange={(e) => change(f._id, { label: e.target.value })} maxLength={80} placeholder="Date of visit" />
                  </div>
                  <div className="w-32 space-y-1">
                    <Label htmlFor={`${f._id}_type`} className="text-xs">Kind</Label>
                    <select id={`${f._id}_type`} value={f.type} onChange={(e) => change(f._id, { type: e.target.value })} className={selectClass}>
                      {TYPES.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
                    </select>
                  </div>
                  <div className="flex pb-1">
                    <button type="button" aria-label={`Move ${f.label || "field"} up`} disabled={i === 0} onClick={() => setFields((p) => move(p, i, i - 1))}
                      className="rounded p-1 text-muted-foreground hover:text-foreground disabled:opacity-30"><ArrowUp className="h-3.5 w-3.5" /></button>
                    <button type="button" aria-label={`Move ${f.label || "field"} down`} disabled={i === fields.length - 1} onClick={() => setFields((p) => move(p, i, i + 1))}
                      className="rounded p-1 text-muted-foreground hover:text-foreground disabled:opacity-30"><ArrowDown className="h-3.5 w-3.5" /></button>
                    <button type="button" aria-label={`Remove ${f.label || "field"}`} onClick={() => setFields((p) => p.filter((x) => x._id !== f._id))}
                      className="rounded p-1 text-muted-foreground hover:text-destructive"><Trash2 className="h-3.5 w-3.5" /></button>
                  </div>
                </div>
                <div className="grid gap-2 sm:grid-cols-[1fr_11rem]">
                  <Input aria-label={`Hint for AI about ${f.label || "this field"}`} value={f.hint} onChange={(e) => change(f._id, { hint: e.target.value })}
                    maxLength={300} placeholder="Hint for AI (optional), e.g. name and badge number" className="h-8 text-xs" />
                  <select aria-label={`Compare ${f.label || "this field"} with the lead`} value={f.lead} onChange={(e) => change(f._id, { lead: e.target.value })}
                    className={`${selectClass} h-8 text-xs`}>
                    {LEAD.map((l) => <option key={l.key} value={l.key}>{l.label}</option>)}
                  </select>
                </div>
                {f.type === "date" && (
                  <label className="flex items-center gap-2 text-xs text-muted-foreground">
                    <input type="checkbox" checked={!!f.must_be_future} onChange={(e) => change(f._id, { must_be_future: e.target.checked })} />
                    Warn if this date has passed (an expiry date)
                  </label>
                )}
              </div>
            ))}
            <Button type="button" size="sm" variant="outline" onClick={addField}><Plus className="h-4 w-4" /> Add field</Button>
          </div>

          {error && <p role="alert" className="flex items-center gap-2 text-sm text-destructive"><AlertCircle className="h-4 w-4 shrink-0" /> {error}</p>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={saving}>{saving && <Loader2 className="h-4 w-4 animate-spin" />} {isNew ? "Add document" : "Save"}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
