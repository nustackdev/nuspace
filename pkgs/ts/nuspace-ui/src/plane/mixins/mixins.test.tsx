// The PlaneRef's browser-only mixins, driven off its node. Scrollbar:
// follow pins the body to its end as it grows, the person scrolling up
// pauses it and coming back resumes it, a one shot `scroll_to` applies once
// per seq (a replay or a remount moving nothing), and the scroll goes out
// throttled and is kept for the prog's read. Screen: the size, sent when it
// moves. List's window: `near_start` off the top and `near_end` off the
// bottom while there is more past them, once per end id, and the view kept
// as ids land above. Rendered through a
// body wired as a slot wires the PlaneRef, with jsdom's missing layout faked
// on the viewport: its heights and scrollTop, and the ResizeObserver.

import { OPS, readNode, type TreeFrame } from "@nustackdev/ui-core";
import { register, ScrollArea, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import { act, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { coerceScroll, PLANE_REF, planeEntry } from "../ref";
import { useScreen } from "./screen";
import { applyScroll, SCROLL_THROTTLE_MS, useScrollbar } from "./scrollbar";
import { NEAR_PX, useWindow } from "./window";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

// Every observer made, so a test can say "the content grew".
const observers: FakeObserver[] = [];
class FakeObserver {
	targets = new Set<Element>();
	readonly cb: ResizeObserverCallback;
	constructor(cb: ResizeObserverCallback) {
		this.cb = cb;
		observers.push(this);
	}
	observe(el: Element) {
		this.targets.add(el);
	}
	unobserve(el: Element) {
		this.targets.delete(el);
	}
	disconnect() {
		this.targets.clear();
	}
	fire() {
		if (this.targets.size) this.cb([], this as unknown as ResizeObserver);
	}
}
globalThis.ResizeObserver = FakeObserver as unknown as typeof ResizeObserver;

/** The content grew (or shrank): every live observer hears it. */
function grow(to: number) {
	box.height = to;
	act(() => {
		for (const o of [...observers]) o.fire();
	});
}

// The viewport's layout, faked: 100 tall, `box.width` wide, content `box.height` tall.
const box = { height: 100, top: 0, width: 400 };

function viewport(): HTMLElement {
	return host.querySelector("[data-slot=scroll-area-viewport]") as HTMLElement;
}

function fakeLayout(vp: HTMLElement) {
	Object.defineProperty(vp, "clientHeight", { configurable: true, get: () => 100 });
	Object.defineProperty(vp, "clientWidth", { configurable: true, get: () => box.width });
	Object.defineProperty(vp, "scrollHeight", { configurable: true, get: () => box.height });
	Object.defineProperty(vp, "scrollTop", {
		configurable: true,
		get: () => box.top,
		set: (v: number) => {
			box.top = Math.max(0, Math.min(v, box.height - 100));
		},
	});
}

/** The user scrolls the body to `top`. */
function userScroll(top: number) {
	act(() => {
		box.top = top;
		viewport().dispatchEvent(new Event("scroll"));
	});
}

let host: HTMLDivElement;
let root: Root;
const SHELL = ["shell"];
const PATH = [...SHELL, "ui", "p1", "p1"];
const ENTRY = planeEntry(() => null);
register(PLANE_REF, ENTRY);

/** A command as the prog sends it, through the PlaneRef's handler. */
function command(op: string, payload: Record<string, unknown>) {
	act(() => tree.getState().dispatch({ op, ref: PATH, payload }));
}

/** What the PlaneRef answers the prog's read of `field`. */
const read = (field: string) =>
	readNode(ENTRY, tree.getState().getIn(PATH)?.props ?? {}, field)?.value;

let sent: TreeFrame[] = [];
/** The events sent, as `[event, fields]`. */
const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		});

type Wiring = {
	scrollbar?: boolean;
	screen?: boolean;
	list?: boolean;
	before?: boolean;
	after?: boolean;
	ids?: string[];
};

/** A body wired as a slot wires its PlaneRef. */
function Body({
	scrollbar = true,
	screen = false,
	list = false,
	before = false,
	after = false,
	ids = [],
}: Wiring) {
	const viewport = useRef<HTMLDivElement | null>(null);
	const content = useRef<HTMLDivElement | null>(null);
	useScrollbar(PATH, viewport, content, { on: scrollbar, ready: true });
	useScreen(PATH, viewport, screen);
	useWindow(PATH, viewport, ids, { on: list, before, after });
	return (
		<ScrollArea viewportRef={viewport}>
			<div ref={content} />
		</ScrollArea>
	);
}

function draw(wiring: Wiring = {}) {
	act(() => {
		root.render(
			<TooltipProvider>
				<Body {...wiring} />
			</TooltipProvider>,
		);
	});
}

/** A plane drawn, the viewport's layout faked before any effect reads it, then the commands. */
function mount(...commands: [string, Record<string, unknown>][]) {
	act(() => {
		tree.getState().write(PATH.map((s, i) => [s, i === PATH.length - 1 ? PLANE_REF : null]));
	});
	box.top = Math.min(box.top, Math.max(0, box.height - 100));
	draw();
	fakeLayout(viewport());
	for (const [op, payload] of commands) command(op, payload);
}

beforeEach(() => {
	box.height = 100;
	box.top = 0;
	box.width = 400;
	observers.length = 0;
	sent = [];
	tree.getState().setSender((f) => sent.push(f));
	tree.getState().setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.getState().remove(SHELL);
	tree.getState().setSender(null);
	tree.getState().setWatchAll(false);
	vi.useRealTimers();
});

describe("follow", () => {
	it("pins the body to its end as it grows", () => {
		mount(["follow", { mode: "bottom" }]);
		grow(300);
		expect(box.top).toBe(200);
		grow(500);
		expect(box.top).toBe(400);
	});

	it("pauses when the user scrolls up, and resumes at the end", () => {
		mount(["follow", { mode: "bottom" }]);
		grow(300);
		userScroll(120);
		grow(500);
		expect(box.top).toBe(120);
		userScroll(400);
		grow(700);
		expect(box.top).toBe(600);
	});

	it("does nothing while none, and stops when turned off", () => {
		mount();
		grow(300);
		expect(box.top).toBe(0);
		command("follow", { mode: "bottom" });
		grow(400);
		expect(box.top).toBe(300);
		command("follow", { mode: "none" });
		grow(600);
		expect(box.top).toBe(300);
	});
});

describe("a one shot scroll_to", () => {
	it("applies once per seq: the same command again moves nothing", () => {
		box.height = 500;
		mount(["scroll_to", { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(400);
		userScroll(50);
		command("scroll_to", { to: "bottom", seq: "s1" });
		expect(box.top).toBe(50);
		command("scroll_to", { to: "top", seq: "s2" });
		expect(box.top).toBe(0);
		userScroll(70);
		command("scroll_to", { to: "top", seq: "s3" });
		expect(box.top).toBe(0);
	});

	it("does not replay on a remount", () => {
		box.height = 500;
		mount(["scroll_to", { to: "bottom", seq: "s1" }]);
		expect(box.top).toBe(400);
		userScroll(10);
		act(() => root.unmount());
		root = createRoot(host);
		draw();
		fakeLayout(viewport());
		expect(box.top).toBe(10);
	});

	it("drops a malformed command", () => {
		expect(coerceScroll({ to: "middle", seq: "s" })).toBeNull();
		expect(coerceScroll({ to: "top" })).toBeNull();
		expect(coerceScroll({ to: "cell", seq: "s" })).toBeNull();
		expect(coerceScroll({ to: "cell", cell: "c1", seq: 3, smooth: true })).toEqual({
			to: "cell",
			cell: "c1",
			smooth: true,
			seq: "3",
		});
	});

	it("scrolls the viewport to a cell, and waits for one not drawn yet", () => {
		const vp = document.createElement("div");
		fakeLayout(vp);
		box.height = 1000;
		const cmd = { to: "cell" as const, cell: "c2", smooth: false, seq: "s" };
		expect(applyScroll(vp, cmd)).toBe(false);
		const cell = document.createElement("div");
		cell.dataset.cell = "c2";
		vp.append(cell);
		cell.getBoundingClientRect = () => ({ top: 340 }) as DOMRect;
		vp.getBoundingClientRect = () => ({ top: 40 }) as DOMRect;
		expect(applyScroll(vp, cmd)).toBe(true);
		expect(box.top).toBe(300);
	});
});

describe("the scroll event and read", () => {
	it("sends where the body is, throttled, and keeps it for the read", () => {
		vi.useFakeTimers();
		box.height = 500;
		mount();
		userScroll(10);
		userScroll(20);
		userScroll(30);
		expect(events()).toEqual([]);
		act(() => vi.advanceTimersByTime(SCROLL_THROTTLE_MS));
		expect(events()).toEqual([["scroll", { top: 30, height: 100, max: 400 }]]);
		expect(read("scroll")).toEqual({ top: 30, height: 100, max: 400 });
	});

	it("sends nothing without the cap", () => {
		vi.useFakeTimers();
		box.height = 500;
		mount();
		draw({ scrollbar: false });
		userScroll(30);
		act(() => vi.advanceTimersByTime(SCROLL_THROTTLE_MS));
		expect(events()).toEqual([]);
	});
});

describe("Screen", () => {
	it("sends the size as it lands and when it moves, and keeps it for the read", () => {
		mount();
		draw({ screen: true });
		expect(events()).toEqual([["size", { w: 400, h: 100 }]]);
		box.width = 300;
		grow(100);
		expect(events().at(-1)).toEqual(["size", { w: 300, h: 100 }]);
		expect(read("size")).toEqual({ w: 300, h: 100 });
	});

	it("sends nothing without the cap", () => {
		mount();
		draw({ screen: false });
		expect(events()).toEqual([]);
	});
});

describe("List's window", () => {
	it("asks for earlier near the top while there is more before, once per first id", () => {
		box.height = 1000;
		box.top = 900;
		mount();
		draw({ list: true, before: true, ids: ["c5", "c6"] });
		expect(events()).toEqual([]);
		userScroll(NEAR_PX + 50);
		expect(events()).toEqual([]);
		userScroll(NEAR_PX - 50);
		userScroll(10);
		expect(events()).toEqual([["near_start", {}]]);
		// Earlier landed: a new first id may ask again.
		draw({ list: true, before: true, ids: ["c3", "c4", "c5", "c6"] });
		userScroll(0);
		expect(events()).toEqual([
			["near_start", {}],
			["near_start", {}],
		]);
	});

	it("asks for later near the end while there is more after, once per last id", () => {
		box.height = 1000;
		box.top = 0;
		mount();
		draw({ list: true, after: true, ids: ["c1", "c2"] });
		expect(events()).toEqual([]);
		userScroll(900 - NEAR_PX - 50);
		expect(events()).toEqual([]);
		userScroll(900 - NEAR_PX + 50);
		userScroll(890);
		expect(events()).toEqual([["near_end", {}]]);
		// Later landed: a new last id may ask again.
		box.height = 1400;
		draw({ list: true, after: true, ids: ["c1", "c2", "c3", "c4"] });
		userScroll(1300);
		expect(events()).toEqual([
			["near_end", {}],
			["near_end", {}],
		]);
	});

	it("asks nothing where there is no more", () => {
		mount();
		draw({ list: true, ids: ["c1"] });
		userScroll(0);
		expect(events()).toEqual([]);
	});

	it("keeps the view where it was as ids land above", () => {
		box.height = 1000;
		box.top = 900;
		mount();
		draw({ list: true, before: true, ids: ["c5", "c6"] });
		userScroll(300);
		box.height = 1400;
		draw({ list: true, before: true, ids: ["c3", "c4", "c5", "c6"] });
		expect(box.top).toBe(700);
	});

	it("keeps the view as ids prepend with nothing more before", () => {
		box.height = 1000;
		box.top = 0;
		mount();
		draw({ list: true, ids: ["c5", "c6"] });
		userScroll(500);
		box.height = 1200;
		draw({ list: true, ids: ["c4", "c5", "c6"] });
		expect(box.top).toBe(700);
	});
});
