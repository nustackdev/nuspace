// What a drag carries, under a type of its own on the `DataTransfer`, so no
// other drop takes it. While it is on its way a browser tells only the type,
// so what this window drags is also noted here (`dragging`), for whoever has to
// know before it drops. A drag of another window can be read as it drops.

import type * as React from "react";
import { useEffect, useSyncExternalStore } from "react";
import type { Link } from "../core/wire";
import { type ChipMarks, setDragChip } from "./chip";

/** What is dragged. */
export type Payload =
	/** A Cell, from its row in the tree, from its header when it shows by itself, or from its window in the tray. */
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
const readers = new Set<() => void>();

function note(next: Payload | null): void {
	current = next;
	for (const cb of [...readers]) cb();
}

function subscribe(cb: () => void): () => void {
	readers.add(cb);
	return () => readers.delete(cb);
}

/** What this window drags, null when nothing. */
export function dragging(): Payload | null {
	return current;
}

/** The same as a hook, for what says before the drop what it does. */
export function useDragging(): Payload | null {
	return useSyncExternalStore(subscribe, dragging);
}

/** The kind of a drag, off its types, also while it is on its way. Null for anything else. */
export function dragKind(types: readonly string[]): Payload["kind"] | null {
	return KINDS.find((kind) => types.includes(MIME[kind])) ?? null;
}

/** What a drag carries, as it drops. Null for anything else. */
export function readDrag(data: DataTransfer): Payload | null {
	const kind = dragKind(data.types);
	return kind && JSON.parse(data.getData(MIME[kind]));
}

function end(): void {
	document.removeEventListener("drop", end);
	note(null);
}

/** What makes an element one that is dragged as `payload`, asked for as the drag begins. */
export function dragSource(payload: () => Payload, marks?: ChipMarks) {
	return {
		draggable: true,
		onDragStart: (e: React.DragEvent) => {
			const what = payload();
			setDragChip(e, marks);
			e.dataTransfer.effectAllowed = "move";
			e.dataTransfer.setData(MIME[what.kind], JSON.stringify(what));
			note(what);
			// One that is taken off the screen by its drop hears no dragend.
			document.addEventListener("drop", end);
		},
		onDragEnd: end,
	};
}

/**
 * Mount once, at the shell: a drag may drop on what it has just come onto. The
 * browser asks there by `dragenter` first, and one that lets go before the first
 * `dragover` drops nothing if nobody has said yes. Where it lands, and whether it
 * may, is up to who takes the drop.
 */
export function useDragEnter(): void {
	useEffect(() => {
		const enter = (e: DragEvent) => {
			if (e.dataTransfer && dragKind(e.dataTransfer.types)) e.preventDefault();
		};
		window.addEventListener("dragenter", enter);
		return () => window.removeEventListener("dragenter", enter);
	}, []);
}
