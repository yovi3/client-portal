import { createElement, useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { toast } from "sonner";
import { ChoiceCard, SettingsSection } from "@/components/settings/parts";
import { apiFetch } from "@/lib/api";
import { useUser } from "@/lib/UserContext";

// Each person's own look. Saved on their account, so it follows them to any computer.

const THEMES = [
  { key: "light", label: "Light", icon: Sun, hint: "Dark text on light backgrounds" },
  { key: "dark", label: "Dark", icon: Moon, hint: "Light text on dark backgrounds, easier at night" },
  { key: "system", label: "Match my computer", icon: Monitor, hint: "Follows the Windows light or dark setting" },
];
const PANELS = [
  { key: "distinct", label: "Distinct", hint: "Documents warm sand, texts soft blue" },
  { key: "soft", label: "Soft", hint: "Documents light gray, texts white" },
  { key: "plain", label: "Plain", hint: "Both white" },
];
const SIZES = [
  { key: "normal", label: "Normal", sample: "text-sm" },
  { key: "large", label: "Larger", sample: "text-base" },
];

export default function AppearancePane() {
  const { user, updateUser } = useUser();
  const [saving, setSaving] = useState(false);
  const theme = user?.theme || "system";
  const textSize = user?.text_size || "normal";
  const panelColors = user?.panel_colors || "distinct";

  const save = async (change) => {
    setSaving(true);
    const previous = user;
    updateUser({ ...user, ...change }); // show it right away
    try {
      const res = await apiFetch("/me/appearance", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(change),
      });
      if (!res.ok) throw new Error();
      updateUser(await res.json());
      toast.success("Saved");
    } catch {
      updateUser(previous);
      toast.error("That didn't save. Try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-10">
      <SettingsSection id="theme" title="Colors">
        <div role="radiogroup" aria-labelledby="theme-title" className="flex flex-col gap-3 sm:flex-row">
          {THEMES.map(({ key, label, icon, hint }) => (
            <ChoiceCard key={key} label={label} selected={theme === key} onSelect={() => !saving && save({ theme: key })}>
              {createElement(icon, { className: "h-5 w-5", "aria-hidden": true })}
              <span className="font-semibold">{label}</span>
              <span className="text-xs text-muted-foreground">{hint}</span>
            </ChoiceCard>
          ))}
        </div>
      </SettingsSection>

      <SettingsSection id="size" title="Text size" description="Larger makes all text in DSS Connect about one size bigger.">
        <div role="radiogroup" aria-labelledby="size-title" className="flex flex-col gap-3 sm:max-w-md sm:flex-row">
          {SIZES.map(({ key, label, sample }) => (
            <ChoiceCard key={key} label={label} selected={textSize === key} onSelect={() => !saving && save({ text_size: key })}>
              <span className="font-semibold">{label}</span>
              <span className={`${sample} text-muted-foreground`}>Aa Bb 123</span>
            </ChoiceCard>
          ))}
        </div>
      </SettingsSection>

      <SettingsSection id="panels" title="Panel colors" description="How a lead's documents and texts are told apart when they're side by side.">
        <div role="radiogroup" aria-labelledby="panels-title" className="flex flex-col gap-3 sm:flex-row">
          {PANELS.map(({ key, label, hint }) => (
            <ChoiceCard key={key} label={label} selected={panelColors === key} onSelect={() => !saving && save({ panel_colors: key })}>
              {/* a small preview: documents on the left, texts on the right, in this choice's colors */}
              <span data-panel-colors={key} className="flex h-10 w-full overflow-hidden rounded border border-border" aria-hidden>
                <span className="w-2/5 border-r border-border bg-[var(--docs-surface)]" />
                <span className="flex-1 bg-[var(--texts-surface)]" />
              </span>
              <span className="font-semibold">{label}</span>
              <span className="text-xs text-muted-foreground">{hint}</span>
            </ChoiceCard>
          ))}
        </div>
      </SettingsSection>
    </div>
  );
}
