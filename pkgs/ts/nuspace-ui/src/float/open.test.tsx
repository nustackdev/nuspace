// Opening in a window: where a pane has the move and what it is, and where
// the plane menu shows "Open in window".

import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PlaneMenuItems } from "../menu/PlaneMenuItems";
import type { MenuParts } from "../menu/parts";
import { paneFloatMove } from "./open";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("paneFloatMove", () => {
	it("has none for a pane already in a float", () => {
		expect(paneFloatMove({ kind: "float" }, "a", "home")).toBeNull();
	});

	it("sends a solo plane's main home", () => {
		expect(paneFloatMove({ kind: "solo" }, "a", "home")).toEqual({ kind: "solo", home: "home" });
	});

	it("has none for the solo home plane, nor before the roles land", () => {
		expect(paneFloatMove({ kind: "solo" }, "home", "home")).toBeNull();
		expect(paneFloatMove({ kind: "solo" }, "a", "")).toBeNull();
	});

	it("takes a plane item out of its desk", () => {
		expect(paneFloatMove({ kind: "plane", desk: "d", item: "i" }, "a", "home")).toEqual({
			kind: "plane",
			desk: "d",
			item: "i",
		});
	});

	it("takes a pane out of its strip, the home plane's too", () => {
		expect(paneFloatMove({ kind: "strip", desk: "d", item: "s" }, "home", "home")).toEqual({
			kind: "strip",
			desk: "d",
			item: "s",
		});
	});
});

/** Plain buttons for the menu's parts, so the rows render without a menu open. */
const parts: MenuParts = {
	Item: ({ children, onSelect }) => (
		<button type="button" onClick={(e: React.MouseEvent) => onSelect?.(e.nativeEvent)}>
			{children}
		</button>
	),
	Separator: () => <hr />,
	Shortcut: () => null,
};

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

const LABEL = "Open in window";
const row = (text: string) =>
	[...host.querySelectorAll("button")].find((b) => b.textContent === text);

describe("the plane menu's float item", () => {
	it("shows with the open items where the caller floats, and floats", () => {
		const float = vi.fn();
		act(() =>
			root.render(<PlaneMenuItems parts={parts} planeId="p1" open={() => {}} float={float} />),
		);
		const labels = [...host.querySelectorAll("button")].map((b) => b.textContent);
		expect(labels.slice(0, 3)).toEqual(["Open", "Open to the side", LABEL]);
		act(() => row(LABEL)?.click());
		expect(float).toHaveBeenCalledOnce();
	});

	it("is left out where the caller has no float", () => {
		act(() => root.render(<PlaneMenuItems parts={parts} planeId="p1" open={() => {}} />));
		expect(row(LABEL)).toBeUndefined();
	});
});
