// The Blocks of a windowed List that are not mounted, brought into view when
// something waits for them or goes to them (`reveal`, ../Page.tsx). The Page
// is drawn whole through `NodeView` over the real kit, on a scroller that is
// VIEW tall; a mounted item is the Block estimate tall, so the heights the list
// sums are true.

import type { Path } from "@nustackdev/ui-core";
import { NodeView, TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ROOT, VIEWPORT } from "../../core/wire";
import { block, DOC, openSpace, page, type Space } from "../../testing/space";
import "../PageRun";
import { type ParkedRequest, patchEditor } from "../state";
import { BLOCK_ESTIMATE } from "./virtualize";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

const VIEW = 300;
const ITEM = BLOCK_ESTIMATE;

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
let space: Space;
const box = { top: 0, height: 0 };

const isItem = (el: Element) => el.getAttribute("data-slot") === "windowed-item";
const ks = (n: number) => Array.from({ length: n }, (_, i) => `c${i}`);

beforeEach(() => {
	vi.spyOn(Element.prototype, "getClientRects").mockImplementation(function (this: Element) {
		return (isItem(this) ? [this.getBoundingClientRect()] : []) as unknown as DOMRectList;
	});
	vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
		return new DOMRect(0, 0, 100, isItem(this) ? ITEM : 0);
	});
	box.top = 0;
	box.height = 0;
	scroller = document.createElement("div");
	scroller.setAttribute("data-radix-scroll-area-viewport", "");
	Object.defineProperty(scroller, "clientHeight", { get: () => VIEW });
	Object.defineProperty(scroller, "scrollHeight", { get: () => box.height });
	Object.defineProperty(scroller, "scrollTop", {
		get: () => box.top,
		set: (v: number) => {
			box.top = Math.max(0, Math.min(v, Math.max(0, box.height - VIEW)));
		},
	});
	scroller.scrollTo = ((to: ScrollToOptions) => {
		scroller.scrollTop = to.top ?? box.top;
		scroller.dispatchEvent(new Event("scroll"));
	}) as typeof scroller.scrollTo;
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
});

afterEach(async () => {
	await act(async () => root.unmount());
	document.body.replaceChildren();
	space.close();
	vi.restoreAllMocks();
});

const frame = () =>
	act(async () => {
		await new Promise<void>((r) => requestAnimationFrame(() => r()));
	});

/** A Page of `ids`, windowed or not, on the Viewer. */
async function paint(ids: string[], virtualize = true) {
	box.height = ids.length * ITEM;
	const kind = { ...DOC, [VIEWPORT.virtualizeEnabled]: virtualize };
	await act(async () => {
		space = openSpace({
			cells: [page("p", ROOT, { kind }), ...ids.map((id) => block(id, "p"))],
			opens: ["p"],
		});
		root.render(
			<TooltipProvider>
				<NodeView path={space.at("p") as Path} />
			</TooltipProvider>,
		);
	});
	await frame();
}

const mounted = (id: string) => host.querySelector(`[data-block="${id}"]`) !== null;

describe("a focus request for a Block not mounted", () => {
	/** Something asks Block `id`'s document for the caret. */
	async function ask(id: string) {
		const req: ParkedRequest = { id: 1, block: id, at: "start", pull: false, ready: false };
		await act(async () => patchEditor(space.at("p") as Path, { requests: [req] }));
		await frame();
	}

	it("brings the Block into view, so it mounts", async () => {
		await paint(ks(200));
		expect(mounted("c150")).toBe(false);
		await ask("c150");
		expect(mounted("c150")).toBe(true);
		expect(mounted("c0")).toBe(false);
	});

	it("leaves the view where it is for a Block already mounted", async () => {
		await paint(ks(200));
		await ask("c1");
		expect(box.top).toBe(0);
		expect(mounted("c0")).toBe(true);
	});

	it("leaves the view for an id the List does not hold", async () => {
		await paint(ks(200));
		await ask("nowhere");
		expect(box.top).toBe(0);
	});

	it("is not asked of a List drawn plainly: every Block is there", async () => {
		await paint(ks(30), false);
		expect(mounted("c29")).toBe(true);
		await ask("c29");
		expect(box.top).toBe(0);
	});
});

describe("the arrows", () => {
	it("bring in the other end of the Page as they wrap round to it", async () => {
		await paint(ks(200));
		const path = space.at("p") as Path;
		await act(async () => patchEditor(path, { selected: ["c0"], anchor: "c0" }));
		expect(mounted("c199")).toBe(false);
		const up = new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true, cancelable: true });
		await act(async () => host.querySelector("[data-page]")?.dispatchEvent(up));
		await frame();
		expect(mounted("c199")).toBe(true);
	});
});
