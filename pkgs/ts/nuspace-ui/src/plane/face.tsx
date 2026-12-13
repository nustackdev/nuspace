// What both faces of the PlaneRef share (./PlaneRef.tsx desktop's,
// ./phone/PhonePlane.tsx the phone's): its props read, what its switches
// offer (`canOf`), its writes bound, and the Viewport hooks that drive the
// slot's scroller. Nothing here draws the editor, so the phone loads none of
// desktop's.

import type { Path } from "@nustackdev/ui-core";
import { type RefObject, useMemo } from "react";
import { useSlotHost } from "../slot/host";
import { useAnchor, useScreen, useScroll } from "./mixins/viewport";
import { canOf, planeAt, usePlaneProps } from "./ref";
import { planeWrites } from "./writes";

/** The slot's fallback for a protocol this build cannot read. */
export const PROTOCOL_FALLBACK = { reason: "protocol", error: "" } as const;

/** What the PlaneRef at `path` drives, whatever its face: its props, what they offer, its writes. */
export function usePlaneRef(path: Path, content: RefObject<HTMLElement | null>) {
	const props = usePlaneProps(path);
	const at = planeAt(path);
	const host = useSlotHost();
	const key = path.join("\0");
	const kind = props.arrangement.kind;
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const writes = useMemo(() => planeWrites(path, at.plane, kind), [key, kind]);
	const can = useMemo(() => canOf(props), [props]);
	const ready = props.protocol !== null;
	useScroll(path, host.viewport, content, { scroll: props.viewport.scroll, ready });
	useScreen(path, host.viewport, props.viewport.screen);
	useAnchor(host.viewport, props.arrangement.cells, kind === "list");
	return { props, can, at, host, writes };
}
