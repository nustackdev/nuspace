// What both faces of the PlaneRef share (./PlaneRef.tsx desktop's,
// ../phone/PhonePlane.tsx the phone's): its props read, what its switches
// offer (`canOf`), its writes bound, the Viewport hooks that drive the
// slot's scroller, and a List's settings (../arrangement/list/List.tsx).
// Nothing here draws the editor, so the phone loads none of desktop's.

import type { Path } from "@nustackdev/ui-core";
import { type Edge, pathKey, type WindowedListHandle } from "@nustackdev/ui-kit";
import { type RefObject, useCallback, useMemo, useRef } from "react";
import { useSlotHost } from "../../slot/host";
import { readingOrder } from "../arrangement/layout/model";
import type { ListSettings } from "../arrangement/list/List";
import { useFollow } from "../viewport/follow";
import { useScreen } from "../viewport/screen";
import { type ApplyScroll, useScroll } from "../viewport/scroll";
import { applyWindowed } from "../viewport/virtualize";
import { canOf, emitPlane, planeAt, usePlaneFollow, usePlaneOrder, usePlaneProps } from "./ref";
import type { LayoutRow } from "./types";
import { ARRANGEMENT } from "./wire";
import { planeWrites } from "./writes";

/** The slot's fallback for a protocol this build cannot read. */
export const PROTOCOL_FALLBACK = { reason: "protocol", error: "" } as const;

/**
 * What the PlaneRef at `path` drives, whatever its face: its props, what they
 * offer, its writes, the ids it shows in reading order (a List's order, a
 * Layout's rows), and a List's settings (`list`, null for a Layout).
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
	const order = usePlaneOrder(path);
	const isList = kind === "list";
	const windowed = isList && props.viewport.virtualize;

	// A windowed List takes its commands through its list, which reaches a
	// cell not mounted; the last id is read when one applies.
	const handle = useRef<WindowedListHandle | null>(null);
	const last = useRef<string | null>(null);
	last.current = order.at(-1) ?? null;
	const apply = useMemo<ApplyScroll | undefined>(
		() =>
			windowed ? (vp, cmd) => applyWindowed(handle.current, last.current, vp, cmd) : undefined,
		[windowed],
	);
	useScroll(path, host.viewport, content, { scroll: props.viewport.scroll, ready, apply });
	useScreen(path, host.viewport, props.viewport.screen);
	const follow = usePlaneFollow(path);
	// A List follows through its anchor (`list.follow`).
	useFollow(host.viewport, content, isList ? "none" : follow);

	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const onNearEdge = useCallback(
		(edge: Edge) => emitPlane(path, ARRANGEMENT.nearEdge, { edge }),
		[key],
	);
	const list = useMemo<ListSettings | null>(
		() =>
			isList
				? {
						virtualize: props.viewport.virtualize,
						lazy: props.arrangement.lazy,
						follow,
						onNearEdge,
						handle,
					}
				: null,
		[isList, props.viewport.virtualize, props.arrangement.lazy, follow, onNearEdge],
	);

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
	return { props, can, at, host, writes, ids, rows, list };
}
