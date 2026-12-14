// Which slots the tab shows, and the one report of them to the server.
//
// A plane is shown when the stage shows it (the router's routes, in order)
// or when its tray is open over it: a shut tray, a chip in the bar, shows
// nothing. ShellRef `slots.open` ships them all in one list of slot records,
// the stage first, then the open trays the stage does not show, each with
// the plane it shows, the params it is shown with and its viewer override
// ("" for the rule, ./viewer.ts). The server keeps exactly those slots, one
// run each. A slot's id comes from its plane through the one seam (./id.ts),
// the stage's and a tray's alike.
//
// `useShownSlots` runs the report: every time the list changes, and once on
// load, an empty list included, so the server stops running what nobody has
// open. Slots that closed go first, node and drawn UI, and a reopened slot's
// UI is cleared, so nothing it draws predates the ask (./stage.ts
// `settleSlots`). One way: the server writes the params, and a cell that
// follows them reads them again; nothing runs again. A focus move changes
// none of it, so it sends nothing.
//
// The event is the kit's, watch gated: the report goes again once the
// server watches it, so one made before the shell's driver bound is not lost.
//
// Desktop's stage (../stage/Stage.tsx) and the phone stage
// (../mobile/Stage.tsx) both run it. The decision is `shownSlots`, pure; the
// hook only feeds it the router, the tray store and the overrides.

import type { Path } from "@nustackdev/ui-core";
import { emit } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { type Params, paramsOf, useRoutes } from "../core/router";
import { useWatched } from "../core/watched";
import { useOpenTrays } from "../tray/store";
import { slotIdOf } from "./id";
import { settleSlots } from "./stage";
import type { ViewerOverride } from "./viewer";
import { forgetSlotViewers, useSlotViewers } from "./viewers";

/** A tray: its slot's id, the plane it shows and the params it is shown with. */
export type TrayPlane = { slot: string; plane: string; params: Params };

/** One open slot, as `slots.open` lists it. */
export type SlotRecord = { slot: string; plane: string; params: Params; viewer: ViewerOverride };

/** The ShellRef events, with their fields. */
export type ShellEvents = {
	/** The full ordered list of open slots, whenever any changes and on load. */
	"slots.open": { slots: SlotRecord[] };
	/** Which plane a path url names: answered with `set_resolved {url, id}` on the shell. */
	"url.resolve": { url: string };
	/** Run slot `slot`'s plane again: a new restart token, nav restarts it. */
	"slot.restart": { slot: string };
	/** The ids slot `slot` started and stopped showing of `plane` (../cellframe/shown.ts). */
	"slot.shown": { slot: string; plane: string; show: string[]; hide: string[] };
	/** The explorer in slot `slot` shows a page more cards (../explorer/Explorer.tsx). */
	"explorer.page": { slot: string };
};

/** Send one ShellRef event on the shell at `shell`. */
export function sendShell<K extends keyof ShellEvents>(
	shell: Path,
	event: K,
	fields: ShellEvents[K],
): void {
	emit(shell, event, fields as Record<string, unknown>);
}

/**
 * Every slot shown: the stage's in order, then each open tray the stage does
 * not show, in the order given. Params per slot: the stage's for a plane the
 * stage shows.
 */
export function shownSlots(
	stage: readonly string[],
	stageParams: Readonly<Record<string, Params>>,
	trays: readonly TrayPlane[],
	viewers: Readonly<Record<string, ViewerOverride>> = {},
): SlotRecord[] {
	const out: SlotRecord[] = [];
	const seen = new Set<string>();
	const add = (slot: string, plane: string, params: Params) => {
		if (seen.has(slot)) return;
		seen.add(slot);
		out.push({ slot, plane, params, viewer: viewers[slot] ?? "" });
	};
	for (const id of stage) add(slotIdOf(id), id, stageParams[id] ?? {});
	for (const t of trays) add(t.slot, t.plane, t.params);
	return out;
}

/** Report the shown slots to the shell at `shell` whenever they change. */
export function useShownSlots(shell: Path): void {
	const routes = useRoutes();
	const trays = useOpenTrays();
	const viewers = useSlotViewers();
	const slots = shownSlots(
		routes,
		Object.fromEntries(routes.map((id) => [id, paramsOf(id)])),
		trays,
		viewers,
	);
	const key = JSON.stringify([shell, slots]);
	const watched = useWatched(shell, "slots.open");

	// biome-ignore lint/correctness/useExhaustiveDependencies: the slots are compared by their key.
	useEffect(() => {
		const open = slots.map((s) => s.slot);
		settleSlots(shell, open);
		forgetSlotViewers(open);
		sendShell(shell, "slots.open", { slots });
	}, [key, watched]);
}
