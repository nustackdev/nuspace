// A slot, rendered in jsdom: its head off the space store, its body by the
// viewer rule, the fallback in place of a plane that cannot draw itself
// (never a blank slot), and an absent plane said so, closed where the slot
// has a close, left once its plane goes.

import type { TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { currentRoute, currentRoutes, setDesks, setRoles } from "../core/router";
import type { SlotAt } from "../desk/drag";
import { SPACE } from "../space/store";
import { mountSpace, spaceOp } from "../space/testing";
import { drawnRun, slotPath, uiPath } from "./address";
import { FALLBACK_TEXT, OPEN_IN_EXPLORER } from "./Fallback";
import { SILENT_AFTER } from "./PlaneBody";
import { Slot } from "./Slot";
import { settleSlots } from "./stage";
import { applySlotOp } from "./state";
import { ABSENT_TEXT } from "./titles";
import { setSlotViewer } from "./viewers";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

let host: HTMLDivElement;
let root: Root;
let sent: TreeFrame[] = [];

const SHELL = ["shell"];
const IN_STRIP: SlotAt = { kind: "strip", desk: "desk0001", item: "strip1" };

/** Land on a strip of `path`'s planes, "/a+b", one column each. */
function at(path: string) {
	const planes = path.slice(1).split("+").filter(Boolean);
	const columns = planes.map((plane) => ({
		panes: [{ share: 1, original: { plane, params: {} } }],
	}));
	setDesks({ desk0001: { name: "", items: [{ id: "strip1", kind: "strip", columns }] } });
	setRoles({ home: "", settings: "", search: "" });
	window.history.replaceState(null, "", "/d/desk0001/strip1");
}

/** One op onto slot `slot`'s node, through its own body. */
function slotOp(slot: string, op: string, payload: unknown) {
	act(() => {
		const path = slotPath(SHELL, slot);
		tree.write(path.map((s) => [s, null]));
		const props = { ...(tree.getIn(path)?.props ?? {}) };
		applySlotOp(props, op, payload);
		tree.setProps(path, props);
	});
}

function nodes(...raw: Record<string, unknown>[]) {
	act(() => spaceOp("set_nodes", { nodes: raw }));
}

const plane = (id: string, extra: Record<string, unknown> = {}) => ({
	id,
	kind: "plane",
	name: id,
	title: id.toUpperCase(),
	classes: ["web"],
	parent: "space",
	...extra,
});

function draw(id: string, where: SlotAt = IN_STRIP) {
	act(() => {
		root.render(
			<TooltipProvider>
				<Slot shell={SHELL} at={where} slot={id} plane={id} focused />
			</TooltipProvider>,
		);
	});
}

const button = (label: string) =>
	[...host.querySelectorAll("button")].find((b) => b.textContent === label);

beforeEach(() => {
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
	sent = [];
	tree.setSender((f) => sent.push(f));
	mountSpace();
	setDesks({});
	setRoles({ home: "", settings: "", search: "" });
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	tree.setSender(null);
	tree.setWatchAll(false);
	tree.remove(SHELL);
	tree.remove(SPACE);
});

describe("a slot's head", () => {
	it("names the plane and its trail off the space store", () => {
		nodes(plane("top"), plane("mid", { parent: "top" }), plane("p", { parent: "mid" }));
		slotOp("p", "set_slot", { plane: "p", trail: ["top", "mid"] });
		draw("p");
		const header = host.querySelector("[data-pane-header]");
		expect(header?.textContent).toContain("TOP");
		expect(header?.textContent).toContain("MID");
		expect(header?.textContent).toContain("P");
		nodes(plane("mid", { parent: "top", title: "Middle" }));
		expect(header?.textContent).toContain("Middle");
	});

	it("waits on a skeleton until the plane's node lands, then on its PlaneRef", () => {
		draw("p");
		expect(host.querySelector("[data-viewer-skeleton]")).not.toBeNull();
		nodes(plane("p"));
		expect(host.querySelector("[data-viewer-skeleton]")).not.toBeNull();
		act(() => {
			tree.write(
				uiPath(SHELL, "p", "", "p").map((s, i, all) => [s, i === all.length - 1 ? "Plane" : null]),
			);
		});
		expect(host.querySelector("[data-viewer-skeleton]")).toBeNull();
	});
});

describe("a plane that cannot draw itself", () => {
	it("holds its skeleton while no run is named, however long", () => {
		vi.useFakeTimers();
		try {
			nodes(plane("p"));
			slotOp("p", "set_run", { run: "" });
			draw("p");
			act(() => vi.advanceTimersByTime(SILENT_AFTER * 4));
			expect(host.querySelector("[data-fallback]")).toBeNull();
			expect(host.querySelector("[data-viewer-skeleton]")).not.toBeNull();
		} finally {
			vi.useRealTimers();
		}
	});

	it("says it draws nothing when no PlaneRef lands in time, until one does", () => {
		vi.useFakeTimers();
		try {
			nodes(plane("p"));
			slotOp("p", "set_run", { run: "r1" });
			draw("p");
			expect(host.querySelector("[data-viewer-skeleton]")).not.toBeNull();
			act(() => vi.advanceTimersByTime(SILENT_AFTER - 1));
			expect(host.querySelector("[data-fallback]")).toBeNull();
			act(() => vi.advanceTimersByTime(1));
			expect(host.querySelector('[data-fallback="silent"]')).not.toBeNull();
			expect(host.textContent).toContain(FALLBACK_TEXT.silent);
			expect(button(OPEN_IN_EXPLORER)).toBeDefined();
			act(() => {
				tree.write(
					uiPath(SHELL, "p", "r1", "p").map((s, i, all) => [
						s,
						i === all.length - 1 ? "Plane" : null,
					]),
				);
			});
			expect(host.querySelector("[data-fallback]")).toBeNull();
			expect(host.querySelector("[data-viewer-skeleton]")).toBeNull();
		} finally {
			vi.useRealTimers();
		}
	});

	it("shows a failed run's error in place, with Open in explorer", () => {
		nodes(plane("p"));
		slotOp("p", "set_fallback", { reason: "failed", error: "Traceback: boom" });
		draw("p");
		expect(host.querySelector('[data-fallback="failed"]')).not.toBeNull();
		expect(host.textContent).toContain(FALLBACK_TEXT.failed);
		expect(host.textContent).toContain("Traceback: boom");
		act(() => button(OPEN_IN_EXPLORER)?.click());
		expect(host.querySelector('[data-viewer="explorer"]')).not.toBeNull();
		act(() => setSlotViewer("p", ""));
	});

	it("says a silent plane draws nothing, and a newer protocol needs a newer nuspace", () => {
		nodes(plane("p"));
		slotOp("p", "set_fallback", { reason: "silent" });
		draw("p");
		expect(host.textContent).toContain(FALLBACK_TEXT.silent);
		expect(button(OPEN_IN_EXPLORER)).toBeDefined();
		slotOp("p", "set_fallback", { reason: "protocol" });
		expect(host.textContent).toContain(FALLBACK_TEXT.protocol);
		slotOp("p", "set_fallback", null);
		expect(host.querySelector("[data-fallback]")).toBeNull();
	});
});

describe("a restarted slot", () => {
	const planeRef = (run: string) =>
		act(() => {
			tree.write(
				uiPath(SHELL, "p", run, "p").map((s, i, all) => [s, i === all.length - 1 ? "Plane" : null]),
			);
		});

	it("keeps the old drawing while the new run draws nothing, then says it is silent", () => {
		vi.useFakeTimers();
		try {
			nodes(plane("p"));
			slotOp("p", "set_run", { run: "r1" });
			planeRef("r1");
			draw("p");
			expect(drawnRun(SHELL, "p")).toBe("r1");
			slotOp("p", "set_run", { run: "r2" });
			act(() => vi.advanceTimersByTime(SILENT_AFTER - 1));
			expect(drawnRun(SHELL, "p")).toBe("r1");
			expect(host.querySelector("[data-fallback]")).toBeNull();
			act(() => vi.advanceTimersByTime(1));
			expect(drawnRun(SHELL, "p")).toBe("r2");
			expect(host.querySelector('[data-fallback="silent"]')).not.toBeNull();
			act(() => settleSlots(SHELL, []));
			settleSlots(SHELL, ["p"]);
		} finally {
			vi.useRealTimers();
		}
	});

	it("swaps at once to none", () => {
		nodes(plane("p"));
		slotOp("p", "set_run", { run: "r1" });
		planeRef("r1");
		draw("p");
		slotOp("p", "set_run", { run: "" });
		expect(drawnRun(SHELL, "p")).toBe("");
		expect(tree.getIn(uiPath(SHELL, "p", "r1", "p"))).toBeNull();
		act(() => settleSlots(SHELL, []));
		settleSlots(SHELL, ["p"]);
	});
});

describe("an absent plane", () => {
	it("says it does not exist, titled by its id, with the slot's close", () => {
		slotOp("gone", "set_fallback", { reason: "absent" });
		draw("gone");
		expect(host.textContent).toContain(ABSENT_TEXT);
		expect(host.textContent).toContain("gone");
		expect(button("Close")).toBeDefined();
		expect(button(OPEN_IN_EXPLORER)).toBeUndefined();
	});

	it("has no close on a solo plane", () => {
		slotOp("gone", "set_fallback", { reason: "absent" });
		draw("gone", { kind: "solo" });
		expect(host.textContent).toContain(ABSENT_TEXT);
		expect(button("Close")).toBeUndefined();
	});

	it("closes through the slot's close", () => {
		at("/a+gone");
		slotOp("gone", "set_fallback", { reason: "absent" });
		draw("gone");
		act(() => button("Close")?.click());
		expect(currentRoutes()).toEqual(["a"]);
	});

	it("leaves once its plane goes: a solo slot goes home", () => {
		window.history.replaceState(null, "", "/c/@gone");
		nodes(plane("gone"));
		draw("gone", { kind: "solo" });
		expect(currentRoute().kind).toBe("solo");
		slotOp("gone", "set_fallback", { reason: "absent" });
		expect(window.location.pathname).toBe("/");
	});

	it("stays when it never had its plane: a link to nothing says so", () => {
		window.history.replaceState(null, "", "/c/@never");
		slotOp("never", "set_fallback", { reason: "absent" });
		draw("never", { kind: "solo" });
		expect(window.location.pathname).toBe("/c/@never");
		expect(host.textContent).toContain(ABSENT_TEXT);
	});
});

describe("a slot's writes", () => {
	it("restarts through the shell, never the plane's own ops", async () => {
		const { useSlotMenu } = await import("./menu");
		tree.setWatchAll(true);
		nodes(plane("p"));
		let restart: (() => void) | undefined;
		function Probe() {
			restart = useSlotMenu({ shell: SHELL, at: IN_STRIP, slot: "p", plane: "p" }).restart;
			return null;
		}
		act(() => root.render(<Probe />));
		act(() => restart?.());
		flushOutbox();
		expect(sent.map((f) => [f.ref, f.payload])).toEqual([
			[SHELL, { event: "slot.restart", slot: "p" }],
		]);
	});
});
