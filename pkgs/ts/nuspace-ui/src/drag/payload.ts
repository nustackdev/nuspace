// What a drag carries, under a type of its own on the `DataTransfer`, so no
// other drop takes it. While it is on its way a browser tells only the type,
// so what this window drags is also noted here (`dragging`), for whoever has to
// know before it drops. A drag of another window can be read as it drops.

import type * as React from "react";
import type { Link } from "../core/wire";
import { setDragChip } from "./chip";

/** What is dragged. */
export type Payload =
	/** A Cell, from its row in the tree, or from the header of its Viewer when it shows by itself. */
	| { kind: "link"; link: Link }
	/** An item of a desk, from its row, or from its header when it is a Cell alone. */
	| { kind: "item"; desk: string; item: string }
	/** A pane of a strip, from its row or its header. */
	| { kind: "pane"; desk: string; item: string; cell: string };

const MIME = {
	link: "application/x-nuspace-link",
	item: "application/x-nuspace-item",
	pane: "application/x-nuspace-pane",
} as const;

const KINDS = Object.keys(MIME) as Payload["kind"][];

let current: Payload | null = null;

/** What this window drags, null when nothing. */
export function dragging(): Payload | null {
	return current;
}

/** The kind of a drag, also while it is on its way. Null for anything else. */
export function dragKind(data: DataTransfer | null): Payload["kind"] | null {
	return KINDS.find((kind) => data?.types.includes(MIME[kind])) ?? null;
}

/** What a drag carries, as it drops. Null for anything else. */
export function readDrag(data: DataTransfer | null): Payload | null {
	const kind = dragKind(data);
	return kind && data ? JSON.parse(data.getData(MIME[kind])) : null;
}

function end(): void {
	current = null;
	document.removeEventListener("drop", end);
}

/** What makes an element one that is dragged as `payload`, asked for as the drag begins. */
export function dragSource(payload: () => Payload) {
	return {
		draggable: true,
		onDragStart: (e: React.DragEvent) => {
			setDragChip(e);
			current = payload();
			e.dataTransfer.effectAllowed = "move";
			e.dataTransfer.setData(MIME[current.kind], JSON.stringify(current));
			// One that is taken off the screen by its drop hears no dragend.
			document.addEventListener("drop", end);
		},
		onDragEnd: end,
	};
}
