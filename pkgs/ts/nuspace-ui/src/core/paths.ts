// Path urls, the wire half: asking the server which plane a path url names,
// hearing its answer, and keeping the bar on the shown plane's path. The
// router (./router.ts) keeps the answers and decides; this file only moves
// them between it and the stage.
//
// The ask is ShellRef `url.resolve {url}`, on the shell's own path like
// `slots.open`. The answer is the shell's write `set_resolved {url, id}`,
// `id` "" for nothing there: the ShellRef node's write handler, which both
// stages share (`applyShellWrite`), hands it to the router. Any other write
// to the node (the `/` menu at boot) lands as props, as the store's default
// write would.
//
// The bar: while a plane shows solo, its path is its slot's trail (the
// planes above it, top first, root left out) and its own name, names being
// required and unique per parent, all read off the space store, their rows
// held while the bar follows them. Once all
// have landed the router is told (`showPath`), and again on every change, so
// a rename or a move while it shows moves the bar too, and on every move of
// the bar, so a permalink to the plane already shown lands on its path.

import type { Path, Props } from "@nustackdev/ui-core";
import { pathKey, useNodeSelect } from "@nustackdev/ui-kit";
import { useEffect, useMemo } from "react";
import { slotPath } from "../slot/address";
import { slotIdOf } from "../slot/id";
import { sendShell } from "../slot/shown";
import { usePlaneNodes } from "../space/store";
import type { SpaceNode } from "../space/types";
import { onResolveAsk, setResolved, showPath, useBarPath, useRoute } from "./router";
import { useWatched } from "./watched";

/** Apply one inbound payload to the ShellRef node: a `set_resolved` to the router, the rest as props. */
export function applyShellWrite(props: Props, payload: unknown): void {
	if (payload === undefined) return;
	const p = payload && typeof payload === "object" && !Array.isArray(payload) ? payload : null;
	if (!p) {
		props.value = payload;
		return;
	}
	const r = p as Record<string, unknown>;
	if (r.op === "set_resolved") {
		if (typeof r.url === "string") setResolved(r.url, typeof r.id === "string" ? r.id : "");
		return;
	}
	Object.assign(props, r);
}

/** A node's name in its parent: its path segment. */
function nameOf(node: SpaceNode | undefined): string {
	return node ? node.name || node.title : "";
}

/**
 * The names of the path of the plane `plane` in the slot at `slot`, top
 * first, root left out: what its path url spells. Null until its trail and
 * names land, and for no slot. Reads the slot's trail and each node on it,
 * and wakes on nothing else.
 */
export function useSlotNames(slot: Path | null | undefined, plane: string): string[] | null {
	const trail = useNodeSelect(slot ?? NOWHERE, (n) =>
		slot ? (n?.props.trail as string[] | undefined) : undefined,
	);
	const ids = useMemo(() => (trail ? [...trail, plane] : NO_IDS), [trail, plane]);
	const nodes = usePlaneNodes(ids);
	const names = trail ? nodes.map((node) => nameOf(node ?? undefined)) : [];
	const key = trail && names.every(Boolean) ? JSON.stringify(names) : "";
	return useMemo(() => (key ? (JSON.parse(key) as string[]) : null), [key]);
}

const NOWHERE: Path = ["\0"];
const NO_IDS: string[] = [];

/**
 * Ask the server for path urls on the shell at `shell`, and keep the bar on
 * the solo plane's path. Asks only once the server listens for `url.resolve`:
 * an ask sent before would be dropped, and the url never asked again.
 */
export function usePathUrls(shell: Path): void {
	const key = pathKey(shell);
	const listening = useWatched(shell, "url.resolve");
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		if (!listening) return;
		return onResolveAsk((url) => sendShell(shell, "url.resolve", { url }));
	}, [key, listening]);

	const route = useRoute();
	const plane = route.kind === "solo" ? route.plane : "";
	const names = useSlotNames(plane ? slotPath(shell, slotIdOf(plane)) : null, plane);
	// Again on every move of the bar: a link to the plane already shown
	// (a permalink) lands on its path too.
	const bar = useBarPath();
	// biome-ignore lint/correctness/useExhaustiveDependencies: `bar` is the trigger, read by showPath itself.
	useEffect(() => {
		if (plane && names) showPath(plane, names);
	}, [plane, names, bar]);
}
