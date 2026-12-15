// A windowed List's cells not mounted, brought into view when something
// waits for them: on desktop a focus request for one (../base/Plane.tsx
// `reveal`, through the List's handle), on the phone a cell just added
// (../phone/PhonePlane.tsx), whichever lands first, its id or its cell.
// Both faces drawn whole through `NodeView` over the real kit, in a slot
// whose scroller is VIEWPORT tall; a mounted item is the cell estimate tall,
// so the heights the list sums are true.

import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import { NodeView, register, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { openAddCell } from "../../mobile/addCell";
import { slotPath, uiPath } from "../../slot/address";
import { type SlotHost, SlotHostContext } from "../../slot/host";
import { created } from "../../space/create";
import { mountSpace, spaceOp } from "../../space/testing";
import { PlaneRef } from "../base/PlaneRef";
import { PLANE_REF, planeEntry } from "../base/ref";
import { type FocusReq, readEditor } from "../base/state";
import { ARRANGEMENT, MEMBERSHIP, VIEWPORT } from "../base/wire";
import { PhonePlane } from "../phone/PhonePlane";
import { CELL_ESTIMATE } from "./virtualize";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

const SHELL = ["shell"];
const PATH = uiPath(SHELL, "p1", "", "p1");
const SLOT = slotPath(SHELL, "p1");
const VIEW = 300;
const ITEM = CELL_ESTIMATE;

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
let sent: TreeFrame[] = [];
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
	sent = [];
	mountSpace();
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
});

afterEach(async () => {
	await act(async () => root.unmount());
	document.body.replaceChildren();
	tree.remove(SHELL);
	tree.remove(["space"]);
	tree.setSender(null);
	tree.setWatchAll(false);
	vi.restoreAllMocks();
});

const slot: SlotHost = {
	focused: false,
	active: true,
	viewport: {
		get current() {
			return scroller;
		},
	},
	handle: { current: null },
};

const frame = () =>
	act(async () => {
		await new Promise<void>((r) => requestAnimationFrame(() => r()));
	});

/** The prog paints a List of `ids`, add on, windowed or not, and the slot draws it. */
async function paint(ids: string[], virtualize = true) {
	box.height = ids.length * ITEM;
	await act(async () => {
		tree.write([[SHELL[0]], ["slots"], ["p1", "SlotRef"]], {});
		spaceOp("set_nodes", {
			nodes: ids.map((id) => ({ id, kind: "cell", name: id, parent: "p1", source: "" })),
		});
		tree.write(
			PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]),
			{
				protocol: 3,
				[ARRANGEMENT.kind]: "list",
				[ARRANGEMENT.enabled]: true,
				[MEMBERSHIP.addEnabled]: true,
				[VIEWPORT.virtualizeEnabled]: virtualize,
			},
		);
		tree.dispatch({ op: ARRANGEMENT.clear, ref: PATH, payload: {} });
		tree.dispatch({ op: ARRANGEMENT.insert, ref: PATH, payload: { ids, after: "" } });
		root.render(
			<SlotHostContext.Provider value={slot}>
				<TooltipProvider>
					<NodeView path={PATH} />
				</TooltipProvider>
			</SlotHostContext.Provider>,
		);
	});
	await frame();
}

const mounted = (id: string) => host.querySelector(`[data-cell="${id}"]`) !== null;

describe("desktop: a focus request for a cell not mounted", () => {
	beforeEach(() => register(PLANE_REF, planeEntry(PlaneRef)));

	/** Something asks cell `id`'s document for the caret. */
	async function ask(id: string) {
		const req: FocusReq = { id: 1, cellId: id, to: "document", at: "start", pull: false };
		await act(async () => tree.setProps(SLOT, { local: { ...readEditor(SLOT), requests: [req] } }));
		await frame();
	}

	it("brings the cell into view, so it mounts", async () => {
		await paint(ks(200));
		expect(mounted("c150")).toBe(false);
		await ask("c150");
		expect(mounted("c150")).toBe(true);
		expect(mounted("c0")).toBe(false);
	});

	it("leaves the view where it is for a cell already mounted", async () => {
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

	it("is not asked of a List drawn plainly: every cell is there", async () => {
		await paint(ks(30), false);
		expect(mounted("c29")).toBe(true);
		await ask("c29");
		expect(box.top).toBe(0);
	});
});

describe("phone: a cell just added", () => {
	beforeEach(() => register(PLANE_REF, planeEntry(PhonePlane)));

	/** Add an empty cell through the add menu; the token it went with. */
	async function add(): Promise<string> {
		await act(async () => openAddCell());
		const empty = document.querySelector<HTMLElement>("[data-add-cell-menu] [data-spec='']");
		await act(async () => empty?.click());
		const adds = unbatch(sent)
			.filter((f) => f.op === OPS.notify)
			.map((f) => f.payload as Record<string, unknown>)
			.filter((p) => typeof p.token === "string");
		return adds.at(-1)?.token as string;
	}

	it("comes into view when its id lands after the cell", async () => {
		await paint(ks(200));
		const token = await add();
		expect(token).toBeTruthy();
		await paint([...ks(200), "new"]);
		expect(mounted("new")).toBe(false);
		await act(async () => created(token, "new", "new"));
		await frame();
		expect(mounted("new")).toBe(true);
	});

	it("comes into view when the cell lands after its id", async () => {
		await paint(ks(200));
		const token = await add();
		await act(async () => created(token, "new", "new"));
		await paint([...ks(200), "new"]);
		await frame();
		expect(mounted("new")).toBe(true);
	});

	it("is brought in once: the person scrolling away after stays away", async () => {
		await paint(ks(200));
		const token = await add();
		await act(async () => created(token, "new", "new"));
		await paint([...ks(200), "new"]);
		await act(async () => {
			scroller.dispatchEvent(new Event("wheel"));
			scroller.scrollTop = 0;
			scroller.dispatchEvent(new Event("scroll"));
		});
		await frame();
		await paint([...ks(200), "new", "later"]);
		expect(box.top).toBe(0);
		expect(mounted("new")).toBe(false);
	});
});
