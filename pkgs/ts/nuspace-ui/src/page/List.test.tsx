// The List over the real softstone: WindowedList and useScrollAnchor as they ship,
// nothing mocked but jsdom's missing layout. The Viewer's scroller is VIEWPORT
// tall and scrolled where a test puts it; a mounted item box is ITEM tall (the
// Block estimate); the content under the scroller is `height` tall. What is
// checked is the composition: what mounts plainly and windowed, which element
// carries each key, the handle reaching a Block not mounted, and that a lazy one
// asks for more once for each part of it that comes.

import { ITEM_KEY_ATTR, type WindowedListHandle } from "@softstone/ui";
import { act, createRef, type RefObject, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ARRANGEMENT, emitPage } from "../core/wire";
import { List } from "./List";
import { drawnRows } from "./layout/model";
import { BLOCK_ESTIMATE } from "./viewport/virtualize";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("../core/wire", async (real) => ({
	...(await real<typeof import("../core/wire")>()),
	emitPage: vi.fn(),
}));

const VIEWPORT = 300;
/** A mounted item is as tall as one never mounted stands in, so the sums are true. */
const ITEM = BLOCK_ESTIMATE;

let host: HTMLDivElement;
let root: Root;
let scroller: HTMLDivElement;
/** The scroller's scroll state, as a browser would keep it. */
const box = { top: 0, height: 0 };
const handle = createRef<WindowedListHandle | null>() as RefObject<WindowedListHandle | null>;

const isItem = (el: Element) => el.getAttribute("data-slot") === "windowed-item";

beforeEach(() => {
	globalThis.ResizeObserver ??= class {
		observe() {}
		unobserve() {}
		disconnect() {}
	} as unknown as typeof ResizeObserver;
	vi.spyOn(Element.prototype, "getClientRects").mockImplementation(function (this: Element) {
		return (isItem(this) ? [this.getBoundingClientRect()] : []) as unknown as DOMRectList;
	});
	vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
		return new DOMRect(0, 0, 100, isItem(this) ? ITEM : 0);
	});
	box.top = 0;
	box.height = 0;
	scroller = document.createElement("div");
	Object.defineProperty(scroller, "clientHeight", { get: () => VIEWPORT });
	Object.defineProperty(scroller, "scrollHeight", { get: () => box.height });
	Object.defineProperty(scroller, "scrollTop", {
		get: () => box.top,
		set: (v: number) => {
			box.top = Math.max(0, Math.min(v, Math.max(0, box.height - VIEWPORT)));
		},
	});
	host = document.createElement("div");
	scroller.append(host);
	document.body.append(scroller);
	root = createRoot(host);
});

afterEach(async () => {
	vi.mocked(emitPage).mockReset();
	await act(async () => root.unmount());
	scroller.remove();
	vi.restoreAllMocks();
});

const ks = (n: number) => Array.from({ length: n }, (_, i) => `c${i}`);

const viewport = {
	get current() {
		return scroller;
	},
};

/** What it asks its Page for more of. */
const asked = () => vi.mocked(emitPage).mock.calls.map(([, event, said]) => [event, said]);

type Way = { virtualize?: boolean; lazy?: boolean };

function Page({ ids, virtualize = false, lazy = false }: { ids: readonly string[] } & Way) {
	const content = useRef<HTMLDivElement | null>(null);
	const rows = drawnRows(
		ids.map((block) => ({ kind: "block", block })),
		[],
	);
	return (
		<List
			path={["page"]}
			rows={rows}
			viewport={viewport}
			content={content}
			virtualize={virtualize}
			lazy={lazy}
			follow="none"
			handle={handle}
		>
			{({ key }) => <span data-block={key}>{key}</span>}
		</List>
	);
}

/** Draw `ids` on the scroller, ITEM tall each. */
async function draw(ids: readonly string[], way: Way = {}) {
	box.height = ids.length * ITEM;
	await act(async () => root.render(<Page ids={ids} {...way} />));
	await frame();
}

/** The person scrolls to `top`. */
async function scroll(top: number) {
	await act(async () => {
		scroller.dispatchEvent(new Event("wheel"));
		scroller.scrollTop = top;
		scroller.dispatchEvent(new Event("scroll"));
	});
	await frame();
}

const frame = () =>
	act(async () => {
		await new Promise<void>((r) => requestAnimationFrame(() => r()));
	});

const blocks = () =>
	[...host.querySelectorAll<HTMLElement>("[data-block]")].map((el) => el.dataset.block);
const keyed = () =>
	[...host.querySelectorAll<HTMLElement>(`[${ITEM_KEY_ATTR}]`)].map((el) => ({
		key: el.getAttribute(ITEM_KEY_ATTR),
		holds: el.querySelector("[data-block]")?.getAttribute("data-block"),
		slot: el.dataset.slot ?? "item",
	}));

describe("drawn plainly over the real softstone", () => {
	it("mounts every Block, each item carrying its own key", async () => {
		await draw(ks(40));
		expect(blocks()).toEqual(ks(40));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "item")).toBe(true);
		expect(keyed()).toHaveLength(40);
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
		expect(handle.current).toBeNull();
	});
});

describe("windowed over the real softstone", () => {
	it("mounts a run from the top, softstone's item boxes carrying the keys", async () => {
		await draw(ks(200), { virtualize: true });
		const shown = blocks();
		expect(shown[0]).toBe("c0");
		expect(shown.length).toBeGreaterThan(VIEWPORT / ITEM);
		expect(shown.length).toBeLessThan(40);
		expect(shown).toEqual(ks(shown.length));
		expect(keyed().every((k) => k.key === k.holds && k.slot === "windowed-item")).toBe(true);
	});

	it("reaches a Block never mounted through the handle", async () => {
		await draw(ks(200), { virtualize: true });
		expect(blocks()).not.toContain("c150");
		await act(async () => {
			expect(handle.current?.scrollToKey("c150", { align: "start" })).toBe(true);
		});
		await frame();
		expect(blocks()).toContain("c150");
		expect(blocks()).not.toContain("c0");
		expect(handle.current?.scrollToKey("gone")).toBe(false);
	});

	it("turns plain and back with the same Blocks held", async () => {
		await draw(ks(20), { virtualize: true });
		await draw(ks(20));
		expect(blocks()).toEqual(ks(20));
		await draw(ks(20), { virtualize: true });
		expect(blocks()[0]).toBe("c0");
		expect(typeof handle.current?.scrollToKey).toBe("function");
	});

	it("takes no room while it holds none", async () => {
		await draw([], { virtualize: true });
		expect(host.querySelector("[data-slot=windowed-list]")).toBeNull();
	});
});

describe("a lazy one", () => {
	const near = (edge: string) => [ARRANGEMENT.nearEdge, { edge }];

	it("asks for nothing when it isn't lazy", async () => {
		await draw(ks(10));
		await scroll(10 * ITEM);
		expect(asked()).toEqual([]);
	});

	it("asks at the start once, and again only when more came there", async () => {
		await draw(ks(100), { lazy: true });
		expect(asked()).toEqual([near("start")]);
		await scroll(0);
		expect(asked()).toEqual([near("start")]);
		await draw([...ks(100).map((id) => `n${id}`), ...ks(100)], { lazy: true });
		await scroll(0);
		expect(asked()).toEqual([near("start"), near("start")]);
	});

	it("asks at the end as the view comes near it, also when only some are mounted", async () => {
		await draw(ks(100), { lazy: true, virtualize: true });
		vi.mocked(emitPage).mockClear();
		await scroll(40 * ITEM);
		expect(asked()).toEqual([]);
		await scroll(100 * ITEM - VIEWPORT);
		await scroll(100 * ITEM - VIEWPORT - 10);
		expect(asked()).toEqual([near("end")]);
	});

	it("asks at both when it has none", async () => {
		await draw([], { lazy: true });
		expect(asked()).toEqual([near("start"), near("end")]);
	});
});
