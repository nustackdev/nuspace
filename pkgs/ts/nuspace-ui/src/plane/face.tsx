// What both faces of the PlaneRef share (./PlaneRef.tsx desktop's,
// ./phone/PhonePlane.tsx the phone's): its props read, what its switches
// offer (`canOf`), its writes bound, and the Viewport hooks that drive the
// slot's scroller. Nothing here draws the editor, so the phone loads none of
// desktop's.

import type { Path } from "@nustackdev/ui-core";
import { pathKey } from "@nustackdev/ui-kit";
import { type RefObject, useMemo } from "react";
import { useSlotHost } from "../slot/host";
import { readingOrder } from "./layout/model";
import { useKeepView, useScreen, useScroll } from "./mixins/viewport";
import { canOf, planeAt, usePlaneFollow, usePlaneOrder, usePlaneProps } from "./ref";
import type { LayoutRow } from "./types";
import { planeWrites } from "./writes";

/** The slot's fallback for a protocol this build cannot read. */
export const PROTOCOL_FALLBACK = { reason: "protocol", error: "" } as const;

/**
 * What the PlaneRef at `path` drives, whatever its face: its props, what they
 * offer, its writes, and the ids it shows in reading order (a List's order,
 * a Layout's rows).
 */
export function usePlaneRef(path: Path, content: RefObject<HTMLElement | null>) {
	const props = usePlaneProps(path);
	const host = useSlotHost();
	const key = pathKey(path);
	// Kept by the path's value, not its identity: the shell is a prop of every
	// memoized cell, so a fresh array each render would render every cell.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => planeAt(path), [key]);
	const kind = props.arrangement.kind;
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const writes = useMemo(() => planeWrites(path, at.plane, kind), [key, kind]);
	const can = useMemo(() => canOf(props), [props]);
	const ready = props.protocol !== null;
	useScroll(path, host.viewport, content, {
		scroll: props.viewport.scroll,
		ready,
		list: kind === "list",
	});
	useScreen(path, host.viewport, props.viewport.screen);
	const order = usePlaneOrder(path);
	const layoutRows = props.arrangement.rows;
	const layout = kind === "layout";
	// A List is one row per cell of its order; a Layout reads in its rows' order.
	const rows = useMemo<LayoutRow[]>(
		() => (layout ? layoutRows : order.map((cell) => ({ kind: "cell", cell }))),
		[layout, layoutRows, order],
	);
	const ids = useMemo(
		() => (layout ? readingOrder(layoutRows) : order),
		[layout, layoutRows, order],
	);
	const follow = usePlaneFollow(path);
	useKeepView(host.viewport, order, kind === "list" && follow !== "bottom");
	return { props, can, at, host, writes, ids, rows };
}
