import { useEffect, useState } from "react";
import { toast } from "sonner";
import { apiFetch } from "@/lib/api";

// The documents AI can read, and whether reading is turned on (an admin chooses in
// Settings). Asked again each time a screen that needs it opens.
export function useDocumentTemplates(enabled = true) {
  const [data, setData] = useState({ reading_on: false, templates: [] });
  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    apiFetch("/document-templates")
      .then((res) => (res.ok ? res.json() : null))
      .then((d) => { if (d && !cancelled) setData(d); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [enabled]);
  return data;
}

// Read a document now: again, or (templateKey) as this kind of document. True if it started.
export async function startReading(itemId, templateKey) {
  const res = await apiFetch(`/file-request-items/${itemId}/read`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template_key: templateKey || null }),
  });
  if (res.ok) return true;
  const data = await res.json().catch(() => ({}));
  toast.error(typeof data.detail === "string" ? data.detail : "The reading couldn't be started.");
  return false;
}
