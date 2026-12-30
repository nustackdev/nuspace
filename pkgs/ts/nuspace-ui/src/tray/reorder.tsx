// Moving a window along the bar: its item is dragged to a gap between others.
//
// Softstone takes the drop, but doesn't say where on the bar it was. So where a
// window that is being dragged would land is read off the items here, before
// softstone hears of it. The bar has the minimized ones first and the open ones
// after them, each in the order of the tray, so a window moves among those of
// its kind. Where it would not move, there is no spot.

import type * as React from "react";
import { useCallback, useEffect, useState } from "react";
import { trayLine } from "../design";
import { dragSource } from "../drag/payload";
import { moveInTray, trayLink } from "./store";

/** A gap in the bar: before which window, null for last, and the line on it, in px of the window. */
export type Spot = { before: string | null; line: React.CSSProperties };

const ITEM = "data-tray-item";

/** Where softstone has the icon and the name of a window, in the bar and in its header. */
const MARKS = { icon: "[data-slot=tray-icon] > *", title: "[data-slot=tray-title]" };

/** Where `cell` lands in `bar` with the pointer at `x`, `y`. Null where it is already. */
export function spotAt(bar: Element, cell: string, x: number, y: number): Spot | null {
	const items = [...bar.querySelectorAll<HTMLElement>(`[${ITEM}]`)];
	const own = items.find((el) => el.getAttribute(ITEM) === cell);
	const kin = items.filter((el) => el.dataset.state === own?.dataset.state);
	if (!own) return null;
	const across = bar.getAttribute("aria-orientation") !== "vertical";
	const from = kin.indexOf(own);
	const past = (el: Element) => {
		const { left, top, width, height } = el.getBoundingClientRect();
		return across ? x > left + width / 2 : y > top + height / 2;
	};
	const to = kin.filter(past).length;
	if (to === from || to === from + 1) return null;
	const next = kin[to];
	const at = (next ?? kin[to - 1]).getBoundingClientRect();
	// The line is 2px, in the middle of the gap of 2px.
	const line = across
		? { left: next ? at.left - 2 : at.right, top: at.top, width: 2, height: at.height }
		: { left: at.left, top: next ? at.top - 2 : at.bottom, width: at.width, height: 2 };
	return { before: next?.getAttribute(ITEM) ?? null, line };
}

const same = (a: Spot | null, b: Spot | null) => JSON.stringify(a) === JSON.stringify(b);

export type Reorder = ReturnType<typeof useReorder>;

export function useReorder() {
	/** The window that is being dragged by its item, null for none. */
	const [moving, setMoving] = useState<string | null>(null);
	const [spot, setSpot] = useState<Spot | null>(null);

	// However the drag ends: an item that leaves the bar by its drop hears no dragend.
	useEffect(() => {
		const end = () => {
			setMoving(null);
			setSpot(null);
		};
		document.addEventListener("dragend", end);
		document.addEventListener("drop", end);
		return () => {
			document.removeEventListener("dragend", end);
			document.removeEventListener("drop", end);
		};
	}, []);

	/** What drags the window of `cell`: the Cell, with the params it shows with. */
	const dragOf = useCallback((cell: string) => {
		const drag = dragSource(() => ({ kind: "link", link: trayLink(cell) }), MARKS);
		return {
			...drag,
			onDragStart: (e: React.DragEvent) => {
				drag.onDragStart(e);
				setMoving(cell);
			},
		};
	}, []);

	/** A drop on the bar. Whether it was one of a window along it. */
	const drop = (): boolean => {
		if (moving !== null && spot) moveInTray(moving, spot.before);
		return moving !== null;
	};

	/** Where the window that is dragged would land with the pointer at `e`, over `bar` or not. */
	const aim = (e: React.DragEvent, bar: Element | null): Spot | null => {
		const next = moving && bar ? spotAt(bar, moving, e.clientX, e.clientY) : null;
		setSpot((was) => (same(was, next) ? was : next));
		return next;
	};

	return { moving, spot, dragOf, aim, drop };
}

export function SpotLine({ spot }: { spot: Spot }) {
	return <div aria-hidden="true" data-tray-spot="" className={trayLine} style={spot.line} />;
}
