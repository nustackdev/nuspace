// A plane's layout areas on screen: where each area's cells draw, the rails'
// browser state, the edge zones a drag shows, and where a drag aims across
// areas. jsdom lays nothing out, so boxes are placed by hand (`place`) and
// `elementFromPoint` answers what the test says is there.

import { TooltipProvider, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { panePath } from "../../pane/state";
import { Plane } from "../Plane";
import { cell, host, render, VIEWER } from "../plane.testing";
import { emptyLayout, type Layout } from "../types";
import {
	aimAt,
	LAYOUT_AREA,
	LAYOUT_PLANE,
	LAYOUT_ROW,
	LAYOUT_TAKES,
	LAYOUT_ZONE,
	markOf,
	spotIn,
} from "./drag";
import { NARROW, NarrowPane, RAIL_WIDTH, railOf, resetRails, setRail } from "./rails";
import { Zones, zonesOf } from "./Zones";

type Box = { left: number; top: number; width: number; height: number };

function place(el: Element, box: Box): Element {
	el.getBoundingClientRect = () =>
		({ ...box, right: box.left + box.width, bottom: box.top + box.height }) as DOMRect;
	return el;
}

function div(attrs: Record<string, string>, box: Box, ...kids: Element[]): HTMLElement {
	const el = document.createElement("div");
	for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
	el.append(...kids);
	place(el, box);
	return el;
}

/** A cell alone on its row, `width` wide at `left`, 40 tall at `top`; its box inset by the gutters. */
function cellRow(id: string, left: number, width: number, top: number): HTMLElement {
	const body = div(
		{ "data-cell-body": "" },
		{ left: left + 32, top, width: width - 64, height: 40 },
	);
	return div({ "data-cell": id, [LAYOUT_ROW]: id }, { left, top, width, height: 40 }, body);
}

const FULL: Layout = {
	top: [{ kind: "cell", cell: "t" }],
	left: [{ kind: "cell", cell: "l" }],
	body: [
		{ kind: "cell", cell: "a" },
		{ kind: "cell", cell: "b" },
	],
	right: [{ kind: "cell", cell: "r" }],
	bottom: [{ kind: "cell", cell: "z" }],
};

// The pane, 1000 by 600:
//   top     0..1000 x 0..60     t
//   left    0..200  x 60..540   l at 70
//   body    200..800 x 60..540  a at 70, b at 120
//   right   800..1000 x 60..540 r at 70
//   bottom  0..1000 x 540..600  z at 550
function planeDom(plane: string): HTMLElement {
	return div(
		{ [LAYOUT_PLANE]: plane, [LAYOUT_TAKES]: "" },
		{ left: 0, top: 0, width: 1000, height: 600 },
		div(
			{ [LAYOUT_AREA]: "top" },
			{ left: 0, top: 0, width: 1000, height: 60 },
			cellRow("t", 200, 600, 10),
		),
		div(
			{ [LAYOUT_AREA]: "left" },
			{ left: 0, top: 60, width: 200, height: 480 },
			cellRow("l", 0, 200, 70),
		),
		div(
			{ [LAYOUT_AREA]: "body" },
			{ left: 200, top: 60, width: 600, height: 480 },
			cellRow("a", 200, 600, 70),
			cellRow("b", 200, 600, 120),
		),
		div(
			{ [LAYOUT_AREA]: "right" },
			{ left: 800, top: 60, width: 200, height: 480 },
			cellRow("r", 800, 200, 70),
		),
		div(
			{ [LAYOUT_AREA]: "bottom" },
			{ left: 0, top: 540, width: 1000, height: 60 },
			cellRow("z", 200, 600, 550),
		),
	);
}

describe("the spot under the pointer, across areas", () => {
	const root = planeDom("p");

	it("is in the area the pointer is over, indices within it", () => {
		expect(spotIn(root, "p", 400, 12, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "top",
			index: 0,
		});
		expect(spotIn(root, "p", 400, 45, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "top",
			index: 1,
		});
		expect(spotIn(root, "p", 400, 155, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "body",
			index: 2,
		});
		expect(spotIn(root, "p", 400, 300, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "body",
			index: 2,
		});
		expect(spotIn(root, "p", 100, 105, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "left",
			index: 1,
		});
		expect(spotIn(root, "p", 900, 72, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "right",
			index: 0,
		});
		expect(spotIn(root, "p", 400, 585, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "bottom",
			index: 1,
		});
	});

	it("offers beside a cell in body, top and bottom, never in a rail", () => {
		expect(spotIn(root, "p", 760, 80, true)).toEqual({
			kind: "side",
			plane: "p",
			area: "body",
			cell: "a",
			side: "right",
		});
		expect(spotIn(root, "p", 240, 20, true)).toMatchObject({
			kind: "side",
			area: "top",
			cell: "t",
		});
		// The left quarter of a rail's cell is its top half there.
		expect(spotIn(root, "p", 40, 75, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "left",
			index: 0,
		});
	});

	it("is body where the pointer is over no area: the frame's air", () => {
		expect(spotIn(root, "p", 400, -10, true)).toEqual({
			kind: "gap",
			plane: "p",
			area: "body",
			index: 0,
		});
	});
});

describe("the mark a spot draws, by area", () => {
	it("is a line under an area's last row, or a lit zone", () => {
		expect(markOf({ kind: "gap", plane: "p", area: "left", index: 1 }, FULL)).toEqual({
			kind: "end",
			area: "left",
		});
		expect(markOf({ kind: "gap", plane: "p", area: "top", index: 0 }, FULL)).toEqual({
			kind: "above",
			cell: "t",
		});
		expect(markOf({ kind: "area", plane: "p", area: "bottom" }, FULL)).toEqual({
			kind: "area",
			area: "bottom",
		});
	});
});

describe("aiming at an edge zone", () => {
	const was = document.elementFromPoint;
	let under: Element | null = null;

	function seat(plane: string, layout: Layout) {
		const path = panePath(VIEWER, plane);
		tree.getState().write(path.map((s) => [s, null]));
		tree.getState().setProps(path, { layout });
	}

	beforeEach(() => {
		document.elementFromPoint = () => under;
		seat("p1", {
			...emptyLayout(),
			body: [
				{ kind: "cell", cell: "a" },
				{ kind: "cell", cell: "b" },
			],
		});
	});
	afterEach(() => {
		document.elementFromPoint = was;
		tree.getState().remove(VIEWER);
		document.body.replaceChildren();
	});

	it("is the area spot, landing the cell as that area's only row", () => {
		const section = document.createElement("section");
		section.dataset.pane = "p1";
		section.append(planeDom("p1"));
		const zone = div({ [LAYOUT_ZONE]: "left" }, { left: 0, top: 0, width: 40, height: 600 });
		section.append(zone);
		document.body.append(section);
		under = zone;
		const aim = aimAt({ kind: "cell", plane: "p1", cell: "b" }, VIEWER, 10, 300);
		expect(aim?.spot).toEqual({ kind: "area", plane: "p1", area: "left" });
		expect(aim?.op).toEqual({
			op: "layout.set",
			args: {
				layout: {
					...emptyLayout(),
					left: [{ kind: "cell", cell: "b" }],
					body: [{ kind: "cell", cell: "a" }],
				},
			},
		});
	});
});

// -- Drawn ----------------------------------------------------------------------

const ALL = ["t", "l", "a", "b", "r", "z"].map((id) => cell(id));
const areaOfCell = (id: string) =>
	host.querySelector(`[data-cell="${id}"]`)?.closest(`[${LAYOUT_AREA}]`)?.getAttribute(LAYOUT_AREA);

describe("a plane's areas, drawn", () => {
	beforeEach(() => {
		localStorage.clear();
		resetRails();
	});

	it("draws each cell in its area, in reading order", () => {
		render(ALL, { layout: FULL });
		expect(["t", "l", "a", "b", "r", "z"].map(areaOfCell)).toEqual([
			"top",
			"left",
			"body",
			"body",
			"right",
			"bottom",
		]);
		const order = [...host.querySelectorAll<HTMLElement>("[data-cell]")].map((e) => e.dataset.cell);
		expect(order).toEqual(["t", "l", "a", "b", "r", "z"]);
	});

	it("gives an empty area no space: nothing drawn for it", () => {
		render([cell("a")], { layout: { ...emptyLayout(), body: [{ kind: "cell", cell: "a" }] } });
		const areas = [...host.querySelectorAll(`[${LAYOUT_AREA}]`)].map((e) =>
			e.getAttribute(LAYOUT_AREA),
		);
		expect(areas).toEqual(["body"]);
		expect(host.querySelector("[data-rail]")).toBeNull();
	});

	it("folds a rail to its edge and back, kept for the plane", () => {
		render(ALL, { layout: FULL });
		expect(host.querySelector('[data-rail="left"]')).not.toBeNull();
		act(() => host.querySelector<HTMLElement>('[data-rail-fold="left"]')?.click());
		expect(host.querySelector('[data-rail="left"]')).toBeNull();
		expect(host.querySelector('[data-rail-unfold="left"]')).not.toBeNull();
		// A folded rail draws no cells: its zone takes a drop instead.
		expect(host.querySelector('[data-cell="l"]')).toBeNull();
		expect(JSON.parse(localStorage.getItem("nuspace.rails") ?? "{}")).toEqual({
			p1: { left: { folded: true } },
		});
		act(() => host.querySelector<HTMLElement>('[data-rail-unfold="left"]')?.click());
		expect(areaOfCell("l")).toBe("left");
	});

	it("starts its rails folded in a narrow pane, unless unfolded by hand", () => {
		const narrow = document.createElement("div");
		document.body.append(narrow);
		const r = createRoot(narrow);
		const draw = () =>
			act(() =>
				r.render(
					<TooltipProvider>
						<NarrowPane.Provider value={true}>
							<Plane
								stagePath={VIEWER}
								panePath={[...VIEWER, "panes", "p1"]}
								plane={{
									plane_id: "p1",
									title: "",
									meta: { editable: true, width: "doc" },
									cells: ALL,
									layout: FULL,
								}}
								editable
								width="doc"
								notify={() => {}}
							/>
						</NarrowPane.Provider>
					</TooltipProvider>,
				),
			);
		draw();
		expect(narrow.querySelectorAll("[data-rail-folded]").length).toBe(2);
		act(() => setRail("p1", "right", { folded: false }));
		expect(narrow.querySelector('[data-rail="right"]')).not.toBeNull();
		act(() => r.unmount());
		narrow.remove();
	});

	it("draws no grips on a read-only plane", () => {
		render(ALL, { layout: FULL, editable: false });
		expect(host.querySelectorAll("[data-cell-grip][aria-label='Cell options']").length).toBe(6);
		expect(host.querySelector(`[${LAYOUT_TAKES}]`)).toBeNull();
	});
});

describe("rails, as this browser keeps them", () => {
	it("reads a rail nobody touched by its place, within the width bounds", () => {
		expect(railOf(undefined, false)).toEqual({ width: RAIL_WIDTH.DEFAULT, folded: false });
		expect(railOf(undefined, true)).toEqual({ width: RAIL_WIDTH.DEFAULT, folded: true });
		expect(railOf({ folded: false, width: 9999 }, true)).toEqual({
			width: RAIL_WIDTH.MAX,
			folded: false,
		});
		expect(railOf({ width: 10 }, false).width).toBe(RAIL_WIDTH.MIN);
		expect(NARROW).toBeGreaterThan(RAIL_WIDTH.MAX);
	});
});

describe("the edge zones", () => {
	it("are the areas with no rows, and the folded rails", () => {
		expect(zonesOf(FULL, { left: false, right: false })).toEqual([]);
		expect(zonesOf(FULL, { left: true, right: false })).toEqual(["left"]);
		expect(zonesOf({ ...emptyLayout(), body: FULL.body }, { left: false, right: false })).toEqual([
			"top",
			"left",
			"right",
			"bottom",
		]);
	});

	it("show nothing at rest", () => {
		const el = document.createElement("div");
		document.body.append(el);
		const r = createRoot(el);
		act(() => r.render(<Zones plane="p1" layout={FULL} takes narrow={false} />));
		expect(el.querySelector("[data-zones]")).toBeNull();
		act(() => r.unmount());
		el.remove();
	});
});
