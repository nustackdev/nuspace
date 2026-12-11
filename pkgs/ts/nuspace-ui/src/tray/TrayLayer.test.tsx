// The tray layer, rendered in jsdom: a tray pane's header holds the one plane
// menu (../menu/PlaneMenuItems.tsx), placed in the tray, from its `...` and
// from a right-click on the header. No rows of its own. A tray stays as it
// was while the stage shows its plane's parent, solo or on a desk, and while
// the sidebar's lazy tree leaves its plane out; the stage showing the plane
// itself takes it out of the tray, Back included.

import { TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { openPlane, resetRouter, setDesks, setRoles } from "../core/router";
import type { Desk } from "../desk/model";
import { panePath } from "../pane/state";
import type { PlaneTree } from "../sidebar/types";
import { closeTrayPane, getTrays, trayPlane } from "./store";
import { TrayLayer } from "./TrayLayer";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

// The pane's body is not what is under test, nor are its ops.
vi.mock("../viewer/Viewer", () => ({ Viewer: () => null }));
vi.mock("../core/wire", async (orig) => ({
	...(await orig<typeof import("../core/wire")>()),
	notifyOp: vi.fn(),
}));

const STAGE = ["viewer"];

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
	window.history.replaceState({}, "", "/");
	resetRouter();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	act(() => trayPlane({ plane: "p1", params: {} }));
	act(() => {
		tree.getState().write(
			panePath(STAGE, "p1").map((s) => [s, null] as [string, null]),
			{
				head: { title: "Notes", system: false, meta: { editable: true, width: "doc" } },
				cells: [],
				trail: [],
			},
		);
	});
	act(() =>
		root.render(
			<TooltipProvider>
				<TrayLayer stagePath={STAGE} sidebarPath={null} />
			</TooltipProvider>,
		),
	);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	for (const id of getTrays().order) act(() => closeTrayPane(id));
	act(() => tree.getState().remove(STAGE));
});

const items = () =>
	[...document.querySelectorAll<HTMLElement>('[role="menu"] [role^="menuitem"]')].map(
		(i) => i.getAttribute("aria-label") ?? i.textContent?.trim(),
	);

describe("a tray pane's header", () => {
	it("holds the plane menu, placed in the tray", () => {
		const more = document.querySelector('[data-slot="tray-menu"]');
		act(() => {
			more?.dispatchEvent(
				new PointerEvent("pointerdown", { bubbles: true, button: 0, pointerType: "mouse" }),
			);
		});
		const rows = items();
		expect(rows).toContain("Copy plane ID");
		// In the tray already: no Open in tray.
		const open = ["Open", "Open in full", "Open to the side", "Open in a new desk"];
		expect(rows.filter((r) => r?.startsWith("Open"))).toEqual(open);
		expect(rows).toContain("Close");
		expect(rows).toContain("Restart plane");
		expect(rows.some((r) => r?.startsWith("Move"))).toBe(false);
	});

	it("opens the same menu on a right-click anywhere on the header", () => {
		const more = document.querySelector<HTMLElement>('[data-slot="tray-menu"]');
		act(() => {
			more?.dispatchEvent(
				new PointerEvent("pointerdown", { bubbles: true, button: 0, pointerType: "mouse" }),
			);
		});
		const fromMore = items();
		act(() => {
			document.activeElement?.dispatchEvent(
				new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
			);
		});
		const head = more?.closest('[data-slot="tray-item"], [data-slot="tray-header"]');
		act(() => {
			head?.dispatchEvent(
				new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 }),
			);
		});
		expect(document.querySelector('[data-slot="context-menu-content"]')).not.toBeNull();
		expect(document.querySelector('[data-slot="dropdown-menu-content"]')).toBeNull();
		expect(items()).toEqual(fromMore);
	});
});

// -- A child's tray and its parent ---------------------------------------------

const SIDEBAR = ["sidebar"];
const DESK = "deskdesk";

function row(id: string, parent: string, children: string[]): PlaneTree[string] {
	return {
		id,
		kind: id === parent ? "space" : "plane",
		title: id,
		name: id,
		hidden: false,
		parent,
		children,
		spec: "",
		icon: "",
		system: false,
	};
}

/** The sidebar's tree as it lands: root, the parent `pa` with `kids` (none shipped while folded), and their rows. */
function landTree(kids: string[]): void {
	const planes: PlaneTree = { space: row("space", "space", ["pa"]), pa: row("pa", "space", kids) };
	for (const kid of kids) planes[kid] = row(kid, "pa", []);
	act(() => {
		tree.getState().write(
			SIDEBAR.map((s) => [s, null] as [string, null]),
			{ tree: planes, loaded: true },
		);
	});
}

/** The stage on desk item `item`: a plane item on `pa`, or a strip of `pa` and `x`. */
function onDesk(item: "planei" | "stripi"): void {
	const desk: Desk = {
		name: "Work",
		items: [
			{ id: "planei", kind: "plane", original: { plane: "pa", params: {} } },
			{
				id: "stripi",
				kind: "strip",
				columns: [
					{ panes: [{ share: 1, original: { plane: "pa", params: {} } }] },
					{ panes: [{ share: 1, original: { plane: "x", params: {} } }] },
				],
			},
		],
	};
	act(() => {
		window.history.pushState(null, "", `/d/${DESK}/${item}`);
		setRoles({ home: "p_home" });
		setDesks({ [DESK]: desk });
	});
}

const trayItem = () => document.querySelector<HTMLElement>('[data-slot="tray-item"]');
const trayWindow = () =>
	document.querySelector<HTMLElement>('[data-slot="tray"][data-tray-id="p1"]');

/** The tray of `p1` is in the bar and open. */
function asItWas(): void {
	expect(getTrays().order).toEqual(["p1"]);
	expect(getTrays().open).toEqual(["p1"]);
	expect(trayItem()?.hasAttribute("data-locked")).toBe(false);
	expect(trayWindow()?.getAttribute("data-state")).toBe("open");
}

describe("a child's tray while the stage shows its parent", () => {
	beforeEach(() => {
		landTree(["p1"]);
		act(() =>
			root.render(
				<TooltipProvider>
					<TrayLayer stagePath={STAGE} sidebarPath={SIDEBAR} />
				</TooltipProvider>,
			),
		);
	});

	afterEach(() => {
		act(() => tree.getState().remove(SIDEBAR));
		act(() => setDesks(null));
	});

	it("stays as it was with the parent solo", () => {
		act(() => openPlane("pa"));
		asItWas();
	});

	it("stays as it was with the parent as a desk item, and in a strip", () => {
		onDesk("planei");
		asItWas();
		onDesk("stripi");
		asItWas();
	});

	it("stays as it was while the parent's branch is folded", () => {
		act(() => openPlane("pa"));
		landTree([]);
		asItWas();
	});

	it("leaves once the parent's open branch no longer lists it", () => {
		landTree(["p2"]);
		expect(getTrays().order).toEqual([]);
	});

	it("leaves the tray when the stage shows its plane itself, no locked chip", () => {
		act(() => openPlane("p1"));
		expect(getTrays().order).toEqual([]);
		expect(trayItem()).toBeNull();
	});

	it("leaves the tray when Back brings its plane onto the stage", async () => {
		act(() => openPlane("p1"));
		act(() => openPlane("pa"));
		act(() => trayPlane({ plane: "p1", params: {} }));
		expect(getTrays().order).toEqual(["p1"]);
		await act(async () => {
			window.history.back();
			await new Promise((r) => setTimeout(r, 20));
		});
		expect(window.location.pathname).toBe("/c/@p1");
		expect(getTrays().order).toEqual([]);
	});
});
