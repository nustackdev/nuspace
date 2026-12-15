// The node types the mobile shell draws, registered on import. The shared ones
// are ../refs/register.ts. ./App.tsx imports this, so it loads with the mobile
// shell's chunk and never on desktop.
//
// SidebarRef keeps desktop's write body (the sidebar's state is shared) and
// draws nothing in the tree: the mobile shell puts its sidebar screen where it
// wants it and reads the node by its path. ShellRef keeps desktop's write
// body too (../core/paths.ts). The PlaneRef draws its phone face
// (../plane/phone/PhonePlane.tsx), desktop's protocol and handlers.

import { type NodeEntry, register } from "@nustackdev/ui-kit";
import { applyShellWrite } from "../core/paths";
import { PLANE_REF, planeEntry } from "../plane/base/ref";
import { PhonePlane } from "../plane/phone/PhonePlane";
import { applySidebarWrite } from "../sidebar/state";
import { MobileStage } from "./Stage";

export const mobileEntries: Record<string, NodeEntry> = {
	SidebarRef: {
		component: () => null,
		handlers: {
			write: (ctx, payload) => ctx.update((props) => applySidebarWrite(props, payload)),
		},
	},
	ShellRef: {
		component: MobileStage,
		handlers: {
			write: (ctx, payload) => ctx.update((props) => applyShellWrite(props, payload)),
		},
	},
	// The PlaneRef's phone face: desktop's protocol, flattened.
	[PLANE_REF]: planeEntry(PhonePlane),
};

for (const [type, entry] of Object.entries(mobileEntries)) register(type, entry);
