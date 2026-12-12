// The node types the desktop shell draws, registered on import: the desk area
// and the sidebar. The shared ones are ./register.ts. ../App.tsx imports this,
// so it loads with the desktop shell's chunk and never on a phone.

import { type NodeEntry, register } from "@nustackdev/ui-kit";
import { ShellRef } from "./shell";
import { SidebarRef } from "./sidebar";

export const desktopEntries: Record<string, NodeEntry> = { ShellRef, SidebarRef };

for (const [type, entry] of Object.entries(desktopEntries)) register(type, entry);
