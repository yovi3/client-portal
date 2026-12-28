import { FileText, Info, Palette, ScanText } from "lucide-react";
import AboutPane from "./AboutPane";
import AiPane from "./AiPane";
import AppearancePane from "./AppearancePane";
import DocumentsPane from "./DocumentsPane";

// Every tab in Settings, in the order they're listed. To add one: write a pane in this
// folder from the pieces in components/settings/parts.jsx, then add a line here. Its
// address is /settings/<key>.
//
// group: where it's listed. "you" changes things for the signed-in person only; "firm"
//        changes them for everyone, and only admins see those tabs.
// roles: who sees the tab. Left out: everyone who is signed in.

export const GROUPS = [
  { key: "you", label: "You" },
  { key: "firm", label: "Whole firm" },
  { key: "app", label: null },
];

export const PANES = [
  { key: "appearance", group: "you", label: "Appearance", icon: Palette, component: AppearancePane },
  { key: "documents", group: "firm", roles: ["admin"], label: "Documents", icon: FileText, component: DocumentsPane },
  { key: "ai", group: "firm", roles: ["admin"], label: "AI", icon: ScanText, component: AiPane },
  { key: "about", group: "app", label: "About", icon: Info, component: AboutPane },
];

export const panesFor = (user) => PANES.filter((p) => !p.roles || p.roles.includes(user?.role));
