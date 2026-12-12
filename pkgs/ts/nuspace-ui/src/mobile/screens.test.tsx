// The one AppBar: each screen (the sidebar, a plane, a desk) wears exactly
// one, a desk's pages none of their own, and the desk's subtitle names the
// slot on screen, the counter following a swipe. A sidebar row's long-press
// opens the plane menu, the kit's ContextMenu as a bottom sheet.

import { TooltipProvider, TouchProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import * as router from "../core/router";
import type { Desk } from "../desk/model";
import { coerceTree, ROOT_ID } from "../sidebar/types";
import { SPACE } from "../space/store";
import { feedTree } from "../space/testing";
import { MobileDesk } from "./desk/MobileDesk";
import { MobileSlot } from "./MobileSlot";
import { MobileSidebar } from "./sidebar/MobileSidebar";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const DESK = "desk0001";
const STRIP = "item01";
const WIDTH = 375;

const OPS: Desk = {
	name: "Ops",
	items: [
		{
			id: STRIP,
			kind: "strip",
			columns: ["a", "b", "c"].map((plane) => ({
				panes: [{ share: 1, original: { plane, params: {} } }],
			})),
		},
	],
};

let host: HTMLDivElement;
let root: Root;
const restore: (() => void)[] = [];

/** jsdom lays nothing out: a page is WIDTH wide, and a scroll lands at once. */
function layout() {
	const width = Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientWidth");
	Object.defineProperty(HTMLElement.prototype, "clientWidth", {
		configurable: true,
		get: () => WIDTH,
	});
	const scrollTo = Element.prototype.scrollTo;
	Element.prototype.scrollTo = function (this: Element, opts?: ScrollToOptions | number) {
		const left = typeof opts === "object" ? (opts.left ?? 0) : 0;
		this.scrollLeft = left;
		this.dispatchEvent(new Event("scroll"));
	} as typeof Element.prototype.scrollTo;
	const RO = globalThis.ResizeObserver;
	globalThis.ResizeObserver = class {
		observe() {}
		unobserve() {}
		disconnect() {}
	} as unknown as typeof ResizeObserver;
	restore.push(() => {
		if (width) Object.defineProperty(HTMLElement.prototype, "clientWidth", width);
		Element.prototype.scrollTo = scrollTo;
		globalThis.ResizeObserver = RO;
	});
}

beforeEach(() => {
	router.resetRouter();
	layout();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	for (const undo of restore.splice(0)) undo();
});

function draw(node: React.ReactNode) {
	act(() => {
		root.render(
			<TouchProvider value>
				<TooltipProvider>{node}</TooltipProvider>
			</TouchProvider>,
		);
	});
}

// The screen's own headers: the source screen a plane pushes on top wears its own.
const headers = () =>
	[...host.querySelectorAll("[data-slot=app-bar]")].filter(
		(el) => !el.closest("[data-source-screen]"),
	);
const where = () => host.querySelector("[data-desk-title]")?.textContent;

function deskRoute(focus: string): Extract<router.Route, { kind: "item" }> {
	return { kind: "item", desk: DESK, name: OPS.name, item: OPS.items[0], focus };
}

function desk(focus = "a") {
	act(() => router.setDesks({ [DESK]: OPS }));
	draw(<MobileDesk shell={["shell"]} route={deskRoute(focus)} />);
}

describe("one header a screen", () => {
	it("the sidebar wears one, titled Planes, no back", () => {
		draw(<MobileSidebar />);
		expect(headers()).toHaveLength(1);
		expect(headers()[0].textContent).toContain("Planes");
		expect(headers()[0].querySelector("[data-slot=app-bar-back]")).toBeNull();
	});

	it("a plane wears one, its title in it", () => {
		draw(<MobileSlot shell={["shell"]} planeId="p1" />);
		expect(headers()).toHaveLength(1);
		expect(host.querySelector("[data-slot=app-bar-title]")).not.toBeNull();
	});

	it("a desk wears one, and its pages none of their own", () => {
		desk();
		expect(headers()).toHaveLength(1);
		expect(host.querySelectorAll("[data-slot=pager-frame]")).toHaveLength(3);
		expect(headers()[0].textContent).toContain("Ops");
	});
});

describe("the desk's pager", () => {
	it("names the pane on screen with n/m, no buttons", () => {
		desk();
		expect(where()).toMatch(/1\/3$/);
		expect(headers()[0].querySelectorAll("[data-slot=app-bar-action]")).toHaveLength(0);
	});

	it("follows a swipe", () => {
		desk();
		const pager = host.querySelector<HTMLElement>("[data-slot=pager-scroller]");
		act(() => {
			if (!pager) return;
			pager.scrollLeft = 2 * WIDTH;
			pager.dispatchEvent(new Event("scroll"));
		});
		expect(where()).toMatch(/3\/3$/);
	});

	it("has no dots, and no counter on a single page", () => {
		desk();
		// The header, then the pager: no dots.
		const screen = host.querySelector("[data-desk-screen]");
		expect([...(screen?.children ?? [])].map((e) => e.getAttribute("data-slot"))).toEqual([
			"app-bar",
			"pager",
		]);
		expect(host.querySelector("[data-slot=pager-dots]")).toBeNull();
		act(() =>
			router.setDesks({
				[DESK]: {
					name: "Solo",
					items: [{ id: STRIP, kind: "plane", original: { plane: "a", params: {} } }],
				},
			}),
		);
		draw(
			<MobileDesk
				shell={["shell"]}
				route={{
					kind: "item",
					desk: DESK,
					name: "Solo",
					item: { id: STRIP, kind: "plane", original: { plane: "a", params: {} } },
					focus: "a",
				}}
			/>,
		);
		expect(where() ?? "").not.toMatch(/\//);
	});
});

describe("a plane row's long-press", () => {
	afterEach(() => {
		tree.getState().remove(["sidebar"]);
		tree.getState().remove(SPACE);
	});

	it("opens desktop's tree row menu in a sheet, without the desktop rows", () => {
		act(() => {
			tree.getState().write([["sidebar", "SidebarRef"]], { registered: [] });
			feedTree(
				coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["x"] },
					{ id: "x", kind: "plane", title: "X", name: "x", parent: ROOT_ID, children: [] },
				]),
			);
		});
		draw(<MobileSidebar />);
		const row = host.querySelector('[data-plane-row="x"]');
		expect(row).not.toBeNull();
		// Android's own long-press event opens it as a held finger does.
		act(() => {
			row?.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true }));
		});
		const sheet = document.querySelector('[data-plane-menu="x"]');
		expect(sheet?.getAttribute("data-slot")).toBe("bottom-sheet-content");
		const rows = [...(sheet?.querySelectorAll("[data-slot=context-menu-item]") ?? [])].map((e) =>
			e.textContent?.trim(),
		);
		expect(rows).toEqual(
			expect.arrayContaining(["Open", "Open in a new desk", "Delete plane", "Rename…"]),
		);
		expect(rows).not.toContain("Open to the side");
		expect(rows).not.toContain("Open in tray");
	});
});
