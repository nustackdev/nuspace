// The slot header, rendered in jsdom: its trail folds past two parents, and
// every way in opens the one plane menu: a click on the plane's own name or
// icon, the `...`, and a right-click anywhere on the header. Parents stay
// links.

import { TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetRouter } from "../core/router";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { Crumb } from "../plane/base/types";
import { crumbsOf, SlotHeader } from "./SlotHeader";
import { PLANE_MENU } from "./SlotMenu";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const crumb = (id: string): Crumb => ({ id, title: id.toUpperCase() });
const ids = (trail: string[]) =>
	crumbsOf(trail.map(crumb)).map((c) => (c === "fold" ? "..." : c.id));

describe("slot trail", () => {
	it("shows up to two parents, then folds the middle", () => {
		expect(ids([])).toEqual([]);
		expect(ids(["a"])).toEqual(["a"]);
		expect(ids(["a", "b"])).toEqual(["a", "b"]);
		expect(ids(["a", "b", "c"])).toEqual(["a", "...", "c"]);
	});
});

let host: HTMLDivElement;
let root: Root;
const close = vi.fn();

const MENU: PlaneMenuProps = {
	planeId: "p1",
	place: "strip",
	title: "Notes",
	icon: "lucide:cpu",
	names: ["Top", "Notes"],
	close,
	edit: { name: "Notes", icon: "lucide:cpu", rename: () => {}, setIcon: () => {} },
	remove: () => {},
};

beforeEach(() => {
	resetRouter();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	close.mockClear();
	act(() => {
		root.render(
			<TooltipProvider>
				<SlotHeader
					at={{ kind: "strip", desk: "d", item: "s" }}
					planeId="p1"
					title="Notes"
					icon="lucide:cpu"
					trail={[{ id: "top", title: "Top", icon: "emoji:📓" }]}
					focused
					onClose={close}
					menu={MENU}
				/>
			</TooltipProvider>,
		);
	});
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
});

const header = () => host.querySelector<HTMLElement>("[data-pane-header]") as HTMLElement;
const here = () => host.querySelector<HTMLElement>('[aria-current="page"]');
const press = (el: Element | null) =>
	act(() => {
		el?.dispatchEvent(
			new PointerEvent("pointerdown", { bubbles: true, button: 0, pointerType: "mouse" }),
		);
	});
const items = () =>
	[...document.querySelectorAll<HTMLElement>('[role="menu"] [role^="menuitem"]')].map(
		(i) => i.getAttribute("aria-label") ?? i.textContent?.trim(),
	);
const closeMenus = () =>
	act(() => {
		document.activeElement?.dispatchEvent(
			new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
		);
	});

describe("the plane's own crumb", () => {
	it("is plain text with the plane's name, not a control", () => {
		expect(here()?.textContent).toBe("Notes");
		expect(here()?.closest("button")).toBeNull();
		expect(here()?.hasAttribute("aria-haspopup")).toBe(false);
		expect(host.querySelector("input")).toBeNull();
	});

	it("opens no menu on a press on the name", () => {
		press(here());
		expect(items()).toEqual([]);
	});

	it("keeps the parents as links, each with its icon", () => {
		const link = host.querySelector<HTMLAnchorElement>("a");
		expect(link?.textContent).toBe("Top");
		expect(link?.getAttribute("href")).toBe("/c/@top");
	});
});

describe("every way into the header's menu", () => {
	it("opens the same rows from the `...` and a right-click", () => {
		press(host.querySelector(`[aria-label="${PLANE_MENU}"]`));
		const fromMore = items();
		closeMenus();
		act(() => {
			header().dispatchEvent(
				new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2 }),
			);
		});
		expect(document.querySelector('[data-slot="context-menu-content"]')).not.toBeNull();
		expect(document.querySelector('[data-slot="dropdown-menu-content"]')).toBeNull();
		const fromRightClick = items();
		expect(fromMore.length).toBeGreaterThan(5);
		expect(fromMore).toContain("Change icon…");
		expect(fromRightClick).toEqual(fromMore);
	});

	it("closes through the slot's close, from the menu and the X", () => {
		press(host.querySelector(`[aria-label="${PLANE_MENU}"]`));
		const row = [...document.querySelectorAll<HTMLElement>('[role="menuitem"]')].find(
			(i) => i.textContent?.trim() === "Close",
		);
		act(() => row?.click());
		act(() => host.querySelector<HTMLButtonElement>('[aria-label="Close Notes"]')?.click());
		expect(close).toHaveBeenCalledTimes(2);
	});

	it("still drags from the header", () => {
		expect(header().getAttribute("draggable")).toBe("true");
		expect(here()?.closest("[draggable]")).toBe(header());
	});
});
