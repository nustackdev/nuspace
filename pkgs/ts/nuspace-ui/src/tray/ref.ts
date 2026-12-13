// TrayRef: commands into this tab's tray. Mirrors `nuspace/web/refs/tray.py`.
//
// The tray's state stays the browser's (./store.ts, localStorage per
// device); the server, or an agent through it, only asks: `open {plane,
// mode}` puts a plane in the tray as "Open in tray" would (taking it off the
// stage first) and switches the tray to `mode` when it names one; `close
// {plane}` closes its tray quietly. Python reaches one tab's
// (`nuspace.web.tray(sid)`), never every tab's.

import { type NodeEntry, setTrayMode, type TrayMode } from "@nustackdev/ui-kit";
import { openInTray } from "../core/open";
import { closeTrayPane, getTrays, setTrayState } from "./store";

const MODES: readonly string[] = ["bottom", "side", "free"];

function record(raw: unknown): Record<string, unknown> {
	return raw && typeof raw === "object" && !Array.isArray(raw)
		? (raw as Record<string, unknown>)
		: {};
}

/** Apply one TrayRef command. Testable. */
export function applyTrayCommand(op: string, payload: unknown): void {
	const p = record(payload);
	const plane = typeof p.plane === "string" ? p.plane : "";
	if (!plane) return;
	if (op === "open") {
		openInTray(plane);
		const mode = typeof p.mode === "string" ? p.mode : "";
		if (MODES.includes(mode)) setTrayState(setTrayMode(getTrays(), mode as TrayMode));
		return;
	}
	if (op === "close") closeTrayPane(plane);
}

/** The TrayRef node: draws nothing, takes `open` and `close`. */
export const TrayRef: NodeEntry = {
	component: () => null,
	handlers: {
		open: (_ctx, payload) => applyTrayCommand("open", payload),
		close: (_ctx, payload) => applyTrayCommand("close", payload),
	},
};
