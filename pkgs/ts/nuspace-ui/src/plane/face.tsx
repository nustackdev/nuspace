// What both faces of the PlaneRef share (./PlaneRef.tsx desktop's,
// ./phone/PhonePlane.tsx the phone's): its props read, its writes bound,
// the mixins that drive the slot's scroller, and which editing parts its
// props turn on. Nothing here draws the editor, so the phone loads none of
// desktop's.

import type { Path } from "@nustackdev/ui-core";
import { Skeleton } from "@nustackdev/ui-kit";
import { type ReactNode, type RefObject, useMemo } from "react";
import { docContentTrack, docProgramLoadingLine, docRow } from "../design";
import { useSlotHost } from "../slot/host";
import { useScreen } from "./mixins/screen";
import { useScrollbar } from "./mixins/scrollbar";
import { useWindow } from "./mixins/window";
import { type PlaneProps, planeAt, usePlaneProps } from "./ref";
import { arrangementOf, planeWrites } from "./writes";

/** The slot's fallback for a protocol this build cannot read. */
export const PROTOCOL_FALLBACK = { reason: "protocol", error: "" } as const;

/** What the PlaneRef at `path` drives, whatever its face: its writes and its mixins' hooks. */
export function usePlaneRef(path: Path, content: RefObject<HTMLElement | null>) {
	const props = usePlaneProps(path);
	const at = planeAt(path);
	const host = useSlotHost();
	const key = path.join("\0");
	const arrangement = arrangementOf(props.caps);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const writes = useMemo(() => planeWrites(path, at.plane, arrangement), [key, arrangement]);
	const ready = props.protocol !== null;
	useScrollbar(path, host.viewport, content, { on: props.caps.has("scrollbar"), ready });
	useScreen(path, host.viewport, props.caps.has("screen"));
	useWindow(path, host.viewport, props.cells, {
		on: props.caps.has("list"),
		before: props.more_before,
		after: props.more_after,
	});
	return { props, at, host, writes };
}

/** The sentinels a List window draws at its ends, null where nothing runs on. */
export function moreLines(props: PlaneProps): {
	before: ReactNode;
	after: ReactNode;
} {
	const list = props.caps.has("list");
	return {
		before: list && props.more_before ? <MoreLine end="before" /> : null,
		after: list && props.more_after ? <MoreLine end="after" /> : null,
	};
}

/** The editing parts a plane's props turn on: the lock with Edit, the lock with an arrangement. */
export function affordances(props: PlaneProps): { editable: boolean; arrange: boolean } {
	const arranged = props.caps.has("layout") || props.caps.has("list");
	return {
		editable: props.editable && props.caps.has("edit"),
		arrange: props.editable && arranged,
	};
}

/** A List window's sentinel at `end`: core order runs on past it, and is on its way. */
export function MoreLine({ end }: { end: "before" | "after" }) {
	return (
		<div className={docRow} data-more={end} aria-busy="true">
			<div className={docContentTrack}>
				<Skeleton shape="text" className={docProgramLoadingLine} />
			</div>
		</div>
	);
}
