// Opening in the tray: where a pane has the move and what it is, and where
// the plane menu shows "Open in tray" and "Move to tray". The tray holds a
// plane once. The tray pane's own move too: to the stage.

import type * as React from "react";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { currentRoute, resetRouter } from "../core/router";
import { PlaneMenuItems, type PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { MenuParts } from "../menu/parts";
import { paneTrayMove } from "./open";
import { closeTrayPane, getTrays, trayPlane, trayToFull } from "./store";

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
	Label: ({ children }) => <div>{children}</div>,
};

/** The menu of plane p1 at `place`, with what the caller hands. */
function menu(place: PlaneMenuProps["place"], more: Partial<PlaneMenuProps> = {}) {
	const props: PlaneMenuProps = { planeId: "p1", place, title: "P1", names: null, ...more };
	return <PlaneMenuItems parts={parts} {...props} />;
}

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
		act(() => root.render(menu("sidebar", { open: () => {}, side: () => {}, tray })));
		const labels = [...host.querySelectorAll("button")].map((b) => b.textContent);
		const at = labels.indexOf("Open");
		expect(labels.slice(at, at + 3)).toEqual(["Open", "Open to the side", LABEL]);
		act(() => row(LABEL)?.click());
		expect(tray).toHaveBeenCalledOnce();
	});

	it("is left out where the caller has no tray", () => {
		act(() => root.render(menu("sidebar", { open: () => {} })));
		expect(row(LABEL)).toBeUndefined();
	});

	it("says Move to tray on a pane: the pane leaves where it is", () => {
		act(() => root.render(menu("strip", { tray: () => {} })));
		expect(row(LABEL)).toBeUndefined();
		expect(row("Move to tray")).toBeDefined();
	});
});

describe("opening a plane the tray holds already", () => {
	beforeEach(() => {
		window.history.replaceState({}, "", "/");
		resetRouter();
	});
	afterEach(() => {
		for (const id of getTrays().order) act(() => closeTrayPane(id));
	});

	it("never offers Open again in tray", () => {
		act(() => trayPlane({ plane: "p1", params: {} }));
		act(() => root.render(menu("solo", { tray: () => {} })));
		expect(row("Open again in tray")).toBeUndefined();
	});

	it("opens its one tray in front, as it was, never a second", () => {
		act(() => trayPlane({ plane: "p1", params: { run: "7" } }));
		act(() => trayPlane({ plane: "p2", params: {} }));
		act(() => root.render(menu("sidebar", { tray: () => trayPlane({ plane: "p1", params: {} }) })));
		act(() => row(LABEL)?.click());
		const trays = getTrays();
		expect(trays.order).toEqual(["p1", "p2"]);
		expect(trays.front).toBe("p1");
		expect(trays.params.p1).toEqual({ run: "7" });
	});
});

describe("a tray pane's Move to stage", () => {
	beforeEach(() => {
		window.history.replaceState({}, "", "/");
		resetRouter();
	});
	afterEach(() => {
		for (const id of getTrays().order) act(() => closeTrayPane(id));
	});

	it("closes the tray and opens its plane solo", () => {
		act(() => trayPlane({ plane: "p1", params: {} }));
		act(() => trayToFull("p1"));
		expect(getTrays().order).toEqual([]);
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p1" });
	});
});
