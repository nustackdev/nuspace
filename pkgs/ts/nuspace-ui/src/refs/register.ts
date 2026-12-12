// The node types both shells share, registered on import.
//
// Same shape as the kit's own `nodes/index.ts`: one module per type, each
// exporting a `NodeEntry` -- a component, the handlers for the ops the type
// answers itself, and a dispose if it holds a resource. Data and behaviour do
// not share an object; a node's state IS its props.
//
// The modules in this directory are adapters and nothing more: each maps a
// wire type onto a feature (../sidebar, ../stage) and holds no logic of its own.
//
// Every key here is a `_wire_type` on the python side and the two spellings
// have to match exactly. A write addressed at a type nobody registered is
// dropped in silence.
//
// The two types a shell draws, ShellRef and SidebarRef, are the shell's own:
// desktop registers ./stage.ts and ./sidebar.ts (./desktop.ts), the mobile
// shell its own (../mobile/refs.ts), so neither bundle carries the other's
// components. Everything here draws nothing.
//
// Importing this module registers them. `main.tsx` does it once, before the
// shell loads and the socket can dispatch anything.

import { type NodeEntry, register } from "@nustackdev/ui-kit";
import { SlotRef } from "../slot/state";
import { SpaceRef } from "../space/store";
import { TrayRef } from "../tray/ref";
import { DesksRef } from "./desks";
import { ToastRef } from "./toast";

export const nuspaceEntries: Record<string, NodeEntry> = {
	DesksRef,
	ToastRef,
	// The space store (../space/store.ts): every surface names a node off it.
	SpaceRef,
	// One open slot's device data (../slot/state.ts): plane, trail, fallback.
	SlotRef,
	// Commands into this tab's tray (../tray/ref.ts).
	TrayRef,
};

for (const [type, entry] of Object.entries(nuspaceEntries)) register(type, entry);
