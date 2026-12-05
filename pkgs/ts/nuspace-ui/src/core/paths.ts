// Path urls, the wire half: asking the server which plane a path url names,
// hearing its answer, and keeping the bar on the shown plane's path. The
// router (./router.ts) keeps the answers and decides; this file only moves
// them between it and the stage.
//
// The ask is the viewer's `url.resolve {url}`, on the stage's own path like
// `planes.open`. The answer is the viewer's write `set_resolved {url, id}`,
// `id` "" for nothing there: the ViewerRef node's write handler, which both
// stages share (`applyViewerWrite`), hands it to the router. Any other write
// to the node (the `/` menu at boot) lands as props, as the store's default
// write would.
//
// The bar: while a plane shows solo, its path is the pane's trail (the
// planes above it, top first, root left out) and its title, names being
// required and unique per plane. Once both have landed, the router is told
// (`showPath`), and again on every change, so a rename or a move while it
// shows moves the bar too.

import { getNode, type Path, type Props } from "@nustackdev/ui-core";
import { pathKey, useTree } from "@nustackdev/ui-kit";
import { useEffect, useMemo } from "react";
import { paneIdOf } from "../pane/id";
import { panePath } from "../pane/state";
import type { ViewerOps } from "../plane/ops";
import type { Crumb, PaneHead } from "../plane/types";
import { onResolveAsk, setResolved, showPath, useRoute } from "./router";
import { notifyOp } from "./wire";

/** Apply one inbound payload to the ViewerRef node: a `set_resolved` to the router, the rest as props. */
export function applyViewerWrite(props: Props, payload: unknown): void {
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

/** The names of a pane's plane's path, as a key: "" until its head and trail land. */
function pathNames(props: Props | undefined): string {
	const head = props?.head as PaneHead | undefined;
	const trail = props?.trail as Crumb[] | undefined;
	if (!head?.title || !trail || trail.some((c) => !c.title)) return "";
	return JSON.stringify([...trail.map((c) => c.title), head.title]);
}

/**
 * The names of the path of the plane in the pane at `pane`, top first, root
 * left out: what its path url spells. Null until its head and trail land,
 * and for no pane.
 */
export function usePaneNames(pane: Path | null | undefined): string[] | null {
	const names = useTree((s) => (pane ? pathNames(getNode(s.root, pane)?.props) : ""));
	return useMemo(() => (names ? (JSON.parse(names) as string[]) : null), [names]);
}

/** Ask the server for path urls on the viewer at `stagePath`, and keep the bar on the solo plane's path. */
export function usePathUrls(stagePath: Path): void {
	const key = pathKey(stagePath);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(
		() =>
			onResolveAsk((url) => notifyOp<ViewerOps, "url.resolve">(stagePath, "url.resolve", { url })),
		[key],
	);

	const route = useRoute();
	const plane = route.kind === "solo" ? route.plane : "";
	const names = usePaneNames(plane ? panePath(stagePath, paneIdOf(plane)) : null);
	useEffect(() => {
		if (plane && names) showPath(plane, names);
	}, [plane, names]);
}
