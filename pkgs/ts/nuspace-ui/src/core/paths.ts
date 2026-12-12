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
// required and unique per parent, all read off the space store. Once all
// have landed the router is told (`showPath`), and again on every change, so
// a rename or a move while it shows moves the bar too.

import { getNode, type Path, type Props } from "@nustackdev/ui-core";
import { pathKey, useTree } from "@nustackdev/ui-kit";
import { useEffect, useMemo } from "react";
import { slotPath } from "../slot/address";
import { slotIdOf } from "../slot/id";
import { sendShell } from "../slot/shown";
import { spacePath } from "../space/store";
import type { SpaceNode } from "../space/types";
import { onResolveAsk, setResolved, showPath, useRoute } from "./router";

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

/** The names of a slot's plane's path, as a key: "" until its trail and every node on it landed. */
function pathNames(root: Parameters<typeof getNode>[0], slot: Path, plane: string): string {
	const trail = getNode(root, slot)?.props.trail as string[] | undefined;
	const nodes = getNode(root, spacePath())?.props.nodes as Record<string, SpaceNode> | undefined;
	if (!trail || !nodes) return "";
	const names = [...trail, plane].map((id) => nameOf(nodes[id]));
	return names.some((n) => !n) ? "" : JSON.stringify(names);
}

/**
 * The names of the path of the plane `plane` in the slot at `slot`, top
 * first, root left out: what its path url spells. Null until its trail and
 * names land, and for no slot.
 */
export function useSlotNames(slot: Path | null | undefined, plane: string): string[] | null {
	const names = useTree((s) => (slot ? pathNames(s.root, slot, plane) : ""));
	return useMemo(() => (names ? (JSON.parse(names) as string[]) : null), [names]);
}

/** Ask the server for path urls on the shell at `shell`, and keep the bar on the solo plane's path. */
export function usePathUrls(shell: Path): void {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => onResolveAsk((url) => sendShell(shell, "url.resolve", { url })), [key]);

	const route = useRoute();
	const plane = route.kind === "solo" ? route.plane : "";
	const names = useSlotNames(plane ? slotPath(shell, slotIdOf(plane)) : null, plane);
	useEffect(() => {
		if (plane && names) showPath(plane, names);
	}, [plane, names]);
}
