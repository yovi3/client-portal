import { SettingsGroup, SettingsRow } from "@/components/settings/parts";

export default function AboutPane() {
  return (
    <SettingsGroup>
      <SettingsRow label="DSS Connect">
        <p className="pt-1.5 text-sm text-muted-foreground">Texting, documents and leads for Davis, Saperstein &amp; Salomon, connected to LawBase.</p>
      </SettingsRow>
      <SettingsRow label="Designed by">
        <p className="pt-1.5 text-sm text-muted-foreground">Sebastian Kucik, IT Director, Davis, Saperstein &amp; Salomon, P.C.</p>
      </SettingsRow>
    </SettingsGroup>
  );
}
