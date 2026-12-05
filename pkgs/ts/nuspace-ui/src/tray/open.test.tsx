// Opening in the tray: where a pane has the move and what it is, and where
// the plane menu shows "Open in tray" and "Open again in tray".

import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetRouter } from "../core/router";
import { PlaneMenuItems } from "../menu/PlaneMenuItems";
import type { MenuParts } from "../menu/parts";
import { OPEN_AGAIN_IN_TRAY } from "./model";
import { paneTrayAgain, paneTrayMove } from "./open";
import { closeTrayPane, getTrays, trayPlane } from "./store";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("paneTrayMove", () => {
	it("has none for a pane already in a tray", () => {
		expect(paneTrayMove({ kind: "tray" }, "a", "home")).toBeNull();
	});

	it("sends a solo plane home", () => {
		expect(paneTrayMove({ kind: "solo" }, "a", "home")).toEqual({ kind: "solo", home: "home" });
	});

	it("has none for the solo home plane, nor before the roles land", () => {
		expect(paneTrayMove({ kind: "solo" }, "home", "home")).toBeNull();
		expect(paneTrayMove({ kind: "solo" }, "a", "")).toBeNull();
	});

	it("takes a plane item out of its desk", () => {
		expect(paneTrayMove({ kind: "plane", desk: "d", item: "i" }, "a", "home")).toEqual({
			kind: "plane",
			desk: "d",
			item: "i",
		});
	});

	it("takes a pane out of its strip, the home plane's too", () => {
		expect(paneTrayMove({ kind: "strip", desk: "d", item: "s" }, "home", "home")).toEqual({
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

const LABEL = "Open in tray";
const row = (text: string) =>
	[...host.querySelectorAll("button")].find((b) => b.textContent === text);

describe("the plane menu's tray item", () => {
	it("shows with the open items where the caller trays, and trays", () => {
		const tray = vi.fn();
		act(() =>
			root.render(<PlaneMenuItems parts={parts} planeId="p1" open={() => {}} tray={tray} />),
		);
		const labels = [...host.querySelectorAll("button")].map((b) => b.textContent);
		expect(labels.slice(0, 3)).toEqual(["Open", "Open to the side", LABEL]);
		act(() => row(LABEL)?.click());
		expect(tray).toHaveBeenCalledOnce();
	});

	it("is left out where the caller has no tray", () => {
		act(() => root.render(<PlaneMenuItems parts={parts} planeId="p1" open={() => {}} />));
		expect(row(LABEL)).toBeUndefined();
	});
});

describe("the plane menu's open again item", () => {
	beforeEach(() => {
		window.history.replaceState({}, "", "/");
		resetRouter();
	});
	afterEach(() => {
		for (const id of getTrays().order) act(() => closeTrayPane(id));
	});

	it("is left out while the plane shows nowhere", () => {
		act(() => root.render(<PlaneMenuItems parts={parts} planeId="p1" trayAgain={() => {}} />));
		expect(row(OPEN_AGAIN_IN_TRAY)).toBeUndefined();
	});

	it("shows once the plane is in a tray, and opens a second tray on it", () => {
		act(() => trayPlane({ plane: "p1", params: {} }));
		const again = paneTrayAgain({ kind: "solo" }, "p1");
		act(() => root.render(<PlaneMenuItems parts={parts} planeId="p1" trayAgain={again} />));
		act(() => row(OPEN_AGAIN_IN_TRAY)?.click());
		const trays = getTrays();
		expect(trays.order).toHaveLength(2);
		expect(trays.order[0]).toBe("p1");
		expect(trays.planes[trays.order[1]]).toBe("p1");
	});

	it("has none for a tray pane: its own menu has it", () => {
		expect(paneTrayAgain({ kind: "tray" }, "p1")).toBeUndefined();
	});
});
