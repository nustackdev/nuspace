// The tray layer, rendered in jsdom: a tray pane's header holds the one plane
// menu (../menu/PlaneMenuItems.tsx), placed in the tray, from its `...` and
// from a right-click on the header. No rows of its own.

import { TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetRouter } from "../core/router";
import { panePath } from "../pane/state";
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
		expect(rows).toContain("Move to stage");
		expect(rows).toContain("Move to the side");
		expect(rows).toContain("Close");
		expect(rows).toContain("Restart plane");
		expect(rows).not.toContain("Open full");
		expect(rows).not.toContain("Move to tray");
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
