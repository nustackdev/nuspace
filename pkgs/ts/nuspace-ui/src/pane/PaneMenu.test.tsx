// The pane menu: the column group (width presets and moving the column, in a
// strip only, through the router), the path link and the permalink, Close per
// view, and no separator with nothing under it.

import { TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as router from "../core/router";
import type { Desk } from "../desk/model";
import { COPY_LINK, COPY_PERMALINK, PaneMenu, planeLink } from "./PaneMenu";
import { panePath } from "./state";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const ID = "desk0001";

const STRIP = "strip1";
const LONE = "lone01";

/** A strip [a | b | c], and a plane item on e. */
const ROW: Desk = {
	name: "Row",
	items: [
		{
			id: STRIP,
			kind: "strip",
			columns: ["a", "b", "c"].map((plane) => ({
				panes: [{ share: 1, original: { plane, params: {} } }],
			})),
		},
		{ id: LONE, kind: "plane", original: { plane: "e", params: {} } },
	],
};

const ROLES = { home: "", settings: "", search: "" };

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
	router.resetRouter();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	// The copy rows' writeText spy is the secure-page path: jsdom is not one.
	Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	vi.restoreAllMocks();
});

function menu(
	path: string,
	planeId: string,
	onClose?: () => void,
	desk: Desk = ROW,
	pane?: string[],
) {
	window.history.replaceState(null, "", path);
	act(() => {
		router.setDesks({ [ID]: desk });
		router.setRoles(ROLES);
	});
	act(() => {
		root.render(
			<TooltipProvider>
				<PaneMenu
					open
					planeId={planeId}
					meta={null}
					onChange={() => {}}
					onClose={onClose}
					panePath={pane}
				/>
			</TooltipProvider>,
		);
	});
}

const STRIP_URL = `/d/${ID}/${STRIP}`;

const items = () => [...document.querySelectorAll<HTMLElement>('[role^="menuitem"]')];
const item = (label: string) => items().find((i) => i.textContent?.trim() === label);

describe("the pane menu in a strip", () => {
	it("lists the link and Close, no width or move rows", () => {
		menu(STRIP_URL, "b", () => {});
		expect(items().map((i) => i.textContent?.trim())).toEqual([COPY_PERMALINK, "Close"]);
	});

	it("lists the same on a plane item", () => {
		menu(`/d/${ID}/${LONE}`, "e", () => {});
		expect(items().map((i) => i.textContent?.trim())).toEqual([COPY_PERMALINK, "Close"]);
	});
});

describe("the pane's own rows", () => {
	it("copies the permalink: the plane's id url with the pane's params, absolute", async () => {
		const writeText = vi.fn(() => Promise.resolve());
		Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
		const withParams: Desk = {
			...ROW,
			items: [{ id: LONE, kind: "plane", original: { plane: "a", params: { run: "42" } } }],
		};
		menu(`/d/${ID}/${LONE}`, "a", undefined, withParams);
		expect(planeLink("a")).toBe(`${window.location.origin}/c/~a?run=42`);
		await act(async () => item(COPY_PERMALINK)?.click());
		expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/c/~a?run=42`);
	});

	it("copies the path link once the pane's head and trail land: names from the top", async () => {
		const writeText = vi.fn(() => Promise.resolve());
		Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
		const pane = panePath(["viewer"], "a");
		tree.getState().write(
			pane.map((s) => [s, null] as [string, null]),
			{ head: { title: "My notes", system: false, meta: {} }, trail: [{ id: "t", title: "Work" }] },
		);
		menu("/c/~a", "a", undefined, ROW, pane);
		expect(items().map((i) => i.textContent?.trim())).toEqual([COPY_LINK, COPY_PERMALINK]);
		await act(async () => item(COPY_LINK)?.click());
		expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/c/Work/My%20notes`);
		act(() => tree.getState().remove(["viewer"]));
	});

	it("closes through the pane's close", () => {
		const onClose = vi.fn();
		menu(STRIP_URL, "b", onClose);
		act(() => item("Close")?.click());
		expect(onClose).toHaveBeenCalledOnce();
	});

	it("has the permalink and no Close on a solo plane, ending on no separator", () => {
		menu("/c/~p_solo", "p_solo");
		expect(items().map((i) => i.textContent?.trim())).toEqual([COPY_PERMALINK]);
		const content = document.querySelector('[role="menu"]');
		expect(content?.lastElementChild?.getAttribute("role")).not.toBe("separator");
	});
});
