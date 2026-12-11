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
import { currentRoute, openPlane, resetRouter, setDesks, setRoles } from "../core/router";
import { dragging, endDrag, PLANE_MIME, writePlane } from "../desk/dnd";
import { catchLinkDrags } from "../desk/linkDrag";
import { dragLink, fireDragStart } from "../desk/linkDrag.testing";
import type { Desk } from "../desk/model";
import { panePath } from "../pane/state";
import type { PlaneTree } from "../sidebar/types";
import { closeTrayPane, getTrays, inTray, setTrayState, trayLink, trayPlane } from "./store";
import { REPLACE, TrayLayer } from "./TrayLayer";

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
		// In the tray already: no Open in tray, and no bare Open.
		const open = ["Open in full", "Open to the side", "Open in a new desk"];
		expect(rows.filter((r) => r?.startsWith("Open"))).toEqual(open);
		expect(rows).toContain("Close");
		expect(rows).toContain("Restart");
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

// -- Drag and drop ---------------------------------------------------------------

describe("the tray as a drop target and a drag source", () => {
	/** A drag event carrying `data`, by type, as the browser hands it to a drop site. */
	function fire(el: Element, type: string, data: Record<string, string> = {}): Event {
		const event = new Event(type, { bubbles: true, cancelable: true });
		Object.assign(event, {
			dataTransfer: {
				types: Object.keys(data),
				getData: (t: string) => (type === "drop" ? (data[t] ?? "") : ""),
				setData: (t: string, v: string) => {
					data[t] = v;
				},
				dropEffect: "none",
				effectAllowed: "none",
			},
		});
		act(() => {
			el.dispatchEvent(event);
		});
		return event;
	}

	const bar = () => document.querySelector<HTMLElement>('[data-slot="tray-bar"]') as HTMLElement;
	const carry = (plane: string, params: Record<string, string> = {}) => ({
		[PLANE_MIME]: JSON.stringify({ plane, params }),
	});

	afterEach(() => endDrag());

	it("opens a plane dropped on the bar in the tray, off the stage", () => {
		setRoles({ home: "p_home" });
		act(() => openPlane({ plane: "z", params: { k: "v" } }));
		writePlane({ setData() {} } as unknown as DataTransfer, "z");
		const over = fire(bar(), "dragover", carry("z"));
		expect(over.defaultPrevented).toBe(true);
		expect(bar().hasAttribute("data-drop-over")).toBe(true);
		expect(bar().querySelector('[data-slot="tray-drop-label"]')?.textContent).toBe("Open in tray");
		fire(bar(), "drop", carry("z"));
		expect(inTray("z")).toBe(true);
		expect(trayLink("z").params).toEqual({ k: "v" });
		expect(currentRoute()).not.toMatchObject({ kind: "solo", plane: "z" });
	});

	it("opens a plane link dragged from content, dropped on the bar, with its params", () => {
		setRoles({ home: "p_home" });
		const data = { [PLANE_MIME]: dragLink("/c/@z?k=v") };
		expect(fire(bar(), "dragover", data).defaultPrevented).toBe(true);
		expect(bar().querySelector('[data-slot="tray-drop-label"]')?.textContent).toBe("Open in tray");
		fire(bar(), "drop", data);
		expect(inTray("z")).toBe(true);
		expect(trayLink("z").params).toEqual({ k: "v" });
	});

	it("adds a plane link dragged out of a full tray's window, that window's plane kept, every mode", () => {
		setRoles({ home: "p_home" });
		const off = catchLinkDrags(host);
		const was = getTrays().mode;
		try {
			for (const mode of ["side", "bottom", "free"] as const) {
				for (const id of getTrays().order) act(() => closeTrayPane(id));
				for (const id of ["p1", "p2", "p3", "p4", "p5"])
					act(() => trayPlane({ plane: id, params: {} }));
				act(() => setTrayState({ ...getTrays(), mode }));
				act(() => trayPlane({ plane: "p1", params: {} }));
				const a = document.createElement("a");
				a.href = "/c/@z";
				win("p1").append(a);
				const data = fireDragStart(a, a.href).data;
				fire(bar(), "dragover", data);
				fire(bar(), "drop", data);
				a.remove();
				// The full tray lets a shut one go, never the window the link came from.
				expect(getTrays().order, mode).toEqual(["p1", "p3", "p4", "p5", "z"]);
				expect(getTrays().front, mode).toBe("z");
			}
		} finally {
			off();
			act(() => setTrayState({ ...getTrays(), mode: was }));
		}
	});

	it("raises the window of a plane in the tray already, no item marked", () => {
		act(() => trayPlane({ plane: "p2", params: {} }));
		writePlane({ setData() {} } as unknown as DataTransfer, "p1");
		fire(bar(), "dragover", carry("p1"));
		expect(document.querySelector("[data-tray-item][data-drop-over]")).toBeNull();
		expect(bar().querySelector('[data-slot="tray-drop-label"]')?.textContent).toBe("Open in tray");
		fire(bar(), "drop", carry("p1"));
		expect(getTrays().order).toEqual(["p1", "p2"]);
		expect(getTrays().front).toBe("p1");
	});

	/** The window of tray `id`. */
	const win = (id: string) =>
		document.querySelector<HTMLElement>(`[data-slot="tray"][data-tray-id="${id}"]`) as HTMLElement;

	it("replaces a window's plane with one dropped on it, in its slot, saying so", () => {
		act(() => trayPlane({ plane: "p2", params: {} }));
		const before = getTrays();
		writePlane({ setData() {} } as unknown as DataTransfer, "z");
		fire(win("p1"), "dragover", carry("z", { k: "v" }));
		expect(win("p1").hasAttribute("data-drop-over")).toBe(true);
		expect(win("p1").querySelector('[data-slot="tray-drop-label"]')?.textContent).toBe(REPLACE);
		fire(win("p1"), "drop", carry("z", { k: "v" }));
		// p1 leaves the tray; z takes its place in the bar and its open window.
		expect(getTrays().order).toEqual(["z", "p2"]);
		expect(getTrays().open).toEqual(before.open.map((id) => (id === "p1" ? "z" : id)));
		expect(trayLink("z").params).toEqual({ k: "v" });
		expect(inTray("p1")).toBe(false);
	});

	it("takes a plane dropped on a window off the stage", () => {
		setRoles({ home: "p_home" });
		act(() => openPlane({ plane: "z", params: { k: "v" } }));
		writePlane({ setData() {} } as unknown as DataTransfer, "z");
		fire(win("p1"), "drop", carry("z"));
		expect(getTrays().order).toEqual(["z"]);
		expect(trayLink("z").params).toEqual({ k: "v" });
		expect(currentRoute()).toMatchObject({ kind: "solo", plane: "p_home" });
	});

	it("takes a plane dropped on a window out of its own window", () => {
		act(() => trayPlane({ plane: "p2", params: { k: "v" } }));
		writePlane({ setData() {} } as unknown as DataTransfer, trayLink("p2"));
		fire(win("p1"), "drop", carry("p2", { k: "v" }));
		expect(getTrays().order).toEqual(["p2"]);
		expect(trayLink("p2").params).toEqual({ k: "v" });
	});

	it("keeps a window its own plane is dropped on as it was", () => {
		act(() => trayPlane({ plane: "p2", params: {} }));
		const before = getTrays();
		writePlane({ setData() {} } as unknown as DataTransfer, "p1");
		fire(win("p1"), "drop", carry("p1"));
		expect(getTrays().order).toEqual(before.order);
		expect(getTrays().params).toEqual(before.params);
	});

	it("shows an empty bar while a plane is dragged, to drop it on", () => {
		act(() => closeTrayPane("p1"));
		expect(bar().dataset.state).toBe("closed");
		writePlane({ setData() {} } as unknown as DataTransfer, "z");
		fire(document.body, "dragenter", carry("z"));
		expect(bar().dataset.state).toBe("open");
		fire(document.body, "dragend", carry("z"));
		expect(bar().dataset.state).toBe("closed");
	});

	it("takes nothing but a plane, an item or a pane", () => {
		expect(fire(bar(), "dragover", { "text/plain": "hi" }).defaultPrevented).toBe(false);
	});

	it("drags a tray out by its item: the plane with its tray's params, moving from the tray", () => {
		act(() => trayPlane({ plane: "p3", params: { k: "v" } }));
		const button = document.querySelector(
			'[data-tray-item="p3"] [data-slot="tray-item-button"]',
		) as HTMLElement;
		expect(button.getAttribute("draggable")).toBe("true");
		const data: Record<string, string> = {};
		fire(button, "dragstart", data);
		expect(JSON.parse(data[PLANE_MIME])).toEqual({ plane: "p3", params: { k: "v" } });
		expect(dragging()).toEqual({
			kind: "plane",
			link: { plane: "p3", params: { k: "v" } },
			from: "tray",
		});
	});
});
