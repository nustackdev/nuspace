// A Viewer's scroller in jsdom: the harness the Viewport tests share.
//
// A PageRun node at `PATH`, and a body wired as a Viewer wires its PageRun:
// a kit ScrollArea whose viewport is the scroller, a content element inside
// it, and the hooks under test called with both (`draw`). jsdom has no
// layout, so the viewport's is faked: 100 tall, `box.width` wide, content
// `box.height` tall, scrolled to `box.top`, clamped as a browser clamps.
// Every ResizeObserver made is kept, so a test says "the content grew"
// (`grow`). Every event the socket would carry is heard by `events`.
//
// Import it from a test file and the setup and teardown come with it.

import { OPS, readNode, type TreeFrame } from "@nustackdev/ui-core";
import { register, ScrollArea, TooltipProvider, tree, unbatch } from "@nustackdev/ui-kit";
import type * as React from "react";
import { act, type RefObject, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, vi } from "vitest";
import { PAGES, TYPES } from "../../core/wire";
import { pageEntry } from "../ref";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

/** A ResizeObserver that fires when a test says so. */
export class FakeObserver {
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
const observers: FakeObserver[] = [];
globalThis.ResizeObserver = FakeObserver as unknown as typeof ResizeObserver;

/** The viewport's faked layout. */
export const box = { height: 100, top: 0, width: 400 };

/** The content is now `to` tall: every live observer hears it. */
export function grow(to: number) {
	box.height = to;
	act(() => {
		for (const o of [...observers]) o.fire();
	});
}

let host: HTMLDivElement;
let root: Root;

/** The Viewer's scroller. */
export function viewport(): HTMLElement {
	return host.querySelector("[data-slot=scroll-area-viewport]") as HTMLElement;
}

/** Fake `vp`'s layout off `box`. */
export function fakeLayout(vp: HTMLElement) {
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

/** The person scrolls the body to `top`, or without a `hand` the browser does. */
export function userScroll(top: number, hand = true) {
	act(() => {
		if (hand) viewport().dispatchEvent(new Event("wheel"));
		box.top = top;
		viewport().dispatchEvent(new Event("scroll"));
	});
}

export const PATH = [...PAGES, "run-1"];
const ENTRY = pageEntry(() => null);
register(TYPES.pageRun, ENTRY);

/** A command as the program sends it, through the PageRun's handler. */
export function command(op: string, payload: Record<string, unknown>) {
	act(() => tree.dispatch({ op, ref: PATH, payload }));
}

/** What the PageRun answers the program's read of `field`. */
export const read = (field: string) => readNode(ENTRY, tree.getIn(PATH)?.props ?? {}, field)?.value;

let sent: TreeFrame[] = [];
/** The events sent, as `[event, fields]`. */
export const events = () =>
	unbatch(sent)
		.filter((f) => f.op === OPS.notify)
		.map((f) => {
			const { event, ...fields } = f.payload as Record<string, unknown>;
			return [event, fields];
		});

/** The hooks under test, on the Viewer's scroller and the Page's content. */
export type Hooks = (
	viewport: RefObject<HTMLElement | null>,
	content: RefObject<HTMLElement | null>,
) => void;

function Body({ hooks, children }: { hooks: Hooks; children?: React.ReactNode }) {
	const viewport = useRef<HTMLDivElement | null>(null);
	const content = useRef<HTMLDivElement | null>(null);
	hooks(viewport, content);
	return (
		<ScrollArea viewportRef={viewport}>
			<div ref={content}>{children}</div>
		</ScrollArea>
	);
}

/** Draw (or draw again) the body with `hooks`. */
export function draw(hooks: Hooks, children?: React.ReactNode) {
	act(() => {
		root.render(
			<TooltipProvider>
				<Body hooks={hooks}>{children}</Body>
			</TooltipProvider>,
		);
	});
}

/** The PageRun node written, the body drawn, its layout faked before any effect reads it again, then the commands. */
export function mount(hooks: Hooks, ...commands: [string, Record<string, unknown>][]) {
	act(() => {
		tree.write(PATH.map((s, i) => [s, i === PATH.length - 1 ? TYPES.pageRun : null]));
	});
	box.top = Math.min(box.top, Math.max(0, box.height - 100));
	draw(hooks);
	fakeLayout(viewport());
	for (const [op, payload] of commands) command(op, payload);
}

/** Unmount and mount the body afresh, as a remount does. */
export function remount(hooks: Hooks) {
	act(() => root.unmount());
	root = createRoot(host);
	draw(hooks);
	fakeLayout(viewport());
}

beforeEach(() => {
	box.height = 100;
	box.top = 0;
	box.width = 400;
	observers.length = 0;
	sent = [];
	tree.setSender((f) => sent.push(f));
	tree.setWatchAll(true);
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.remove([]);
	tree.setSender(null);
	tree.setWatchAll(false);
	vi.useRealTimers();
});
