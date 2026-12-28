import { useEffect, useState } from "react";
import { AlertTriangle, ExternalLink, KeyRound, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { dayOf, selectClass } from "@/components/settings/helpers";
import { ChoiceCard, PaneLoading, SettingsGroup, SettingsRow, SettingsSection, StatusBadge } from "@/components/settings/parts";
import { apiFetch } from "@/lib/api";

// For admins: which AI reads uploaded documents, for the whole firm, and how each AI is
// connected. The list holds only the AIs approved on the server (DOCUMENT_READERS_APPROVED),
// so nobody can send client documents to an AI the firm hasn't agreed to. An AI that needs
// an API key gets a card under Connections; a new one shows up there by itself. The key
// never comes back from the server: only its last four characters do.

const problem = async (res) => {
  const data = await res.json().catch(() => ({}));
  return typeof data.detail === "string" ? data.detail : "That didn't save. Try again.";
};

const OFF = { key: null, name: "Off", description: "Documents arrive as usual, and nobody's files are read by AI." };

function status(reader, active) {
  if (reader.missing_setup) return { tone: "attention", text: reader.key_hint ? "Choose a model" : "Needs a key" };
  return active ? { tone: "active", text: "In use" } : { tone: "ready", text: "Ready" };
}

export default function AiPane() {
  const [ai, setAi] = useState(null);
  const [failed, setFailed] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiFetch("/document-ai")
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error())))
      .then(setAi)
      .catch(() => setFailed(true));
  }, []);

  const choose = async (key) => {
    setSaving(true);
    try {
      const res = await apiFetch("/document-ai", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active: key }),
      });
      if (!res.ok) return toast.error(await problem(res));
      setAi(await res.json());
      toast.success(key ? "Saved for the whole firm" : "AI reading is off for the whole firm");
    } catch {
      toast.error("That didn't save. Try again.");
    } finally {
      setSaving(false);
    }
  };

  if (failed) return <p className="text-sm text-destructive">This setting couldn't be loaded. Reload the page to try again.</p>;
  if (!ai) return <PaneLoading />;

  const keyed = ai.readers.filter((r) => r.needs_key);
  const changedOn = dayOf(ai.changed_at);

  return (
    <div className="space-y-10">
      <SettingsSection id="ai-reader" title="Reads documents"
        description="One AI for the whole firm. It reads new uploads; documents already read keep what was found.">
        <div role="radiogroup" aria-labelledby="ai-reader-title" className="space-y-2">
          {[OFF, ...ai.readers].map((o) => {
            const selected = ai.active === o.key;
            const badge = o.needs_key ? status(o, selected) : null;
            return (
              <ChoiceCard key={o.key || "off"} variant="row" label={o.name} selected={selected}
                disabled={saving || !!o.missing_setup} onSelect={() => choose(o.key)}>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold">{o.name}</span>
                  <span className="block text-xs text-muted-foreground">
                    {o.missing_setup ? `${o.missing_setup} See Connections below.` : o.description}
                  </span>
                </span>
                {badge && <StatusBadge tone={badge.tone}>{badge.text}</StatusBadge>}
              </ChoiceCard>
            );
          })}
        </div>
        {ai.readers.length === 0 && <p className="text-xs text-muted-foreground">No AI is approved on this server yet.</p>}
        {ai.changed_by && (
          <p className="text-xs text-muted-foreground">Last changed by {ai.changed_by}{changedOn ? ` on ${changedOn}` : ""}.</p>
        )}
      </SettingsSection>

      {keyed.length > 0 && (
        <SettingsSection id="ai-connections" title="Connections"
          description="API keys and models. A key is tried with the AI before it's saved, and only its last four characters are shown again.">
          <div className="space-y-4">
            {keyed.map((r) => <Connection key={r.key} reader={r} active={ai.active === r.key} onSaved={setAi} />)}
          </div>
        </SettingsSection>
      )}
    </div>
  );
}

// One AI's API key and model.
function Connection({ reader, active, onSaved }) {
  const [key, setKey] = useState("");
  const [replacing, setReplacing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [models, setModels] = useState(null);
  const [modelsProblem, setModelsProblem] = useState(null);
  const hasKey = !!reader.key_hint;
  const badge = status(reader, active);

  useEffect(() => {
    setModels(null);
    setModelsProblem(null);
    if (!hasKey) return undefined;
    let current = true;
    apiFetch(`/document-ai/readers/${reader.key}/models`)
      .then(async (res) => {
        if (!current) return;
        if (res.ok) setModels(await res.json());
        else setModelsProblem(await problem(res));
      })
      .catch(() => current && setModelsProblem("The list of models couldn't be loaded. Reload the page to try again."));
    return () => { current = false; };
  }, [reader.key, reader.key_hint, hasKey]);

  const save = async (body, done) => {
    setBusy(true);
    try {
      const res = await apiFetch(`/document-ai/readers/${reader.key}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) return toast.error(await problem(res));
      onSaved(await res.json());
      done?.();
    } catch {
      toast.error("That didn't save. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const saveKey = (e) => {
    e.preventDefault();
    if (!key.trim()) return toast.error("Paste the API key.");
    save({ api_key: key }, () => {
      setKey("");
      setReplacing(false);
      toast.success(`${reader.name} accepted the key`);
    });
  };

  const removeKey = async () => {
    const warning = active ? ` ${reader.name} stops reading documents until a key is entered again.` : "";
    if (!window.confirm(`Remove the ${reader.name} key from this server?${warning}`)) return;
    setBusy(true);
    try {
      const res = await apiFetch(`/document-ai/readers/${reader.key}/key`, { method: "DELETE" });
      if (!res.ok) return toast.error(await problem(res));
      onSaved(await res.json());
      toast.success("Key removed");
    } catch {
      toast.error("That didn't save. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const savedOn = dayOf(reader.key_saved_at);
  const modelChoices = models || (reader.model ? [{ id: reader.model, name: reader.model }] : []);

  return (
    <SettingsGroup>
      <div className="space-y-2 px-4 py-3.5">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h4 className="text-sm font-semibold text-ink">{reader.name}</h4>
          <StatusBadge tone={badge.tone}>{badge.text}</StatusBadge>
          {reader.key_url && (
            <a href={reader.key_url} target="_blank" rel="noreferrer"
              className="ml-auto inline-flex items-center gap-1 rounded text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/50">
              Get a key <ExternalLink className="h-3 w-3" aria-hidden />
            </a>
          )}
        </div>
        {reader.key_note && (
          <p className="flex gap-2 text-xs leading-snug text-muted-foreground">
            <AlertTriangle className="mt-px h-3.5 w-3.5 shrink-0 text-warning" aria-hidden />
            <span>{reader.key_note}</span>
          </p>
        )}
      </div>

      <SettingsRow label="API key" htmlFor={`${reader.key}-key`}
        hint={hasKey && !replacing && (reader.key_saved_by || savedOn)
          ? `Saved${reader.key_saved_by ? ` by ${reader.key_saved_by}` : ""}${savedOn ? ` on ${savedOn}` : ""}.`
          : null}>
        {!hasKey || replacing ? (
          <form onSubmit={saveKey} className="flex flex-col gap-2 sm:flex-row">
            <Input id={`${reader.key}-key`} type="password" autoComplete="off" spellCheck={false} value={key}
              onChange={(e) => setKey(e.target.value)} placeholder="Paste the key" disabled={busy} autoFocus={replacing} />
            <div className="flex gap-2">
              <Button type="submit" disabled={busy}>{busy && <Loader2 className="h-4 w-4 animate-spin" />} Save key</Button>
              {replacing && (
                <Button type="button" variant="ghost" onClick={() => { setReplacing(false); setKey(""); }} disabled={busy}>Cancel</Button>
              )}
            </div>
          </form>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <span id={`${reader.key}-key`} className="inline-flex h-9 items-center gap-2 rounded-md bg-muted px-3 font-mono text-sm tabular">
              <KeyRound className="h-3.5 w-3.5 text-muted-foreground" aria-hidden />
              <span aria-label={`Key ending ${reader.key_hint.slice(-4)}`}>{reader.key_hint}</span>
            </span>
            <Button size="sm" variant="outline" onClick={() => setReplacing(true)} disabled={busy}>Replace</Button>
            <Button size="sm" variant="ghost" className="text-muted-foreground hover:text-destructive" onClick={removeKey} disabled={busy}>Remove</Button>
          </div>
        )}
      </SettingsRow>

      {hasKey && (
        <SettingsRow label="Model" htmlFor={`${reader.key}-model`}
          hint={modelsProblem
            ? <span className="text-destructive">{modelsProblem}</span>
            : "Documents read from now on use this model."}>
          <select id={`${reader.key}-model`} className={`${selectClass} sm:max-w-xs`} value={reader.model || ""}
            disabled={busy || !models} onChange={(e) => save({ model: e.target.value }, () => toast.success("Model saved"))}>
            {modelChoices.map((m) => (
              <option key={m.id} value={m.id}>{m.name}{m.recommended ? " (recommended)" : ""}</option>
            ))}
          </select>
        </SettingsRow>
      )}
    </SettingsGroup>
  );
}
