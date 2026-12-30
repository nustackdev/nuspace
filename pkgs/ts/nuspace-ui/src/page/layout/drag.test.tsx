// Where a drag lands, read off what its Page and the sidebar draw, and what a
// drop sends from there. jsdom lays nothing out, so every box is placed by hand
// (`place`) and `elementFromPoint` answers what the test says is there.

import type { Path } from "@nustackdev/ui-core";
import { NodeView, TooltipProvider } from "@nustackdev/ui-kit";
import { act, type ReactNode, useLayoutEffect, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { CELL_ATTR } from "../../core/addPage";
import { ARRANGEMENT, ROOT, type Row } from "../../core/wire";
import { block, LIST, openSpace, page, type Space } from "../../testing/space";
import "../PageRun";
import type { Can } from "../ref";
import {
	ALREADY_HERE,
	aimAt,
	BLOCK_CHIP,
	dragNow,
	gapAt,
	LAYOUT_COLUMN,
	LAYOUT_ROW,
	markOf,
	NEW_COLUMN,
	SIDE_BY_SIDE,
	spotIn,
	useDropOn,
	zoneAt,
} from "./drag";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

type Box = { left: number; top: number; width: number; height: number };

/** Lay `el` out at `box`, as a browser would have. */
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

/** A Block's row at `top`, `height` tall, across `left`..`left + width`, its box inset by the gutters. */
function blockRow(
	id: string,
	left: number,
	width: number,
	top: number,
	alone = false,
): HTMLElement {
	const body = div(
		{ "data-block-body": "" },
		{ left: left + 50, top, width: width - 100, height: 40 },
	);
	const attrs: Record<string, string> = { "data-block": id };
	if (alone) attrs[LAYOUT_ROW] = id;
	return div(attrs, { left, top, width, height: 40 }, body);
}

// a, rows 0..40  |  strip [b, c] [d], 50..150 (named b)  |  e, 160..200
// Every row 400 wide; the strip's columns 200 each.
const L: Row[] = [
	{ kind: "block", block: "a" },
	{
		kind: "strip",
		columns: [
			{ blocks: ["b", "c"], share: 0.5 },
			{ blocks: ["d"], share: 0.5 },
		],
	},
	{ kind: "block", block: "e" },
];

function pageDom(): HTMLElement {
	const strip = div(
		{ [LAYOUT_ROW]: "b" },
		{ left: 0, top: 50, width: 400, height: 100 },
		div(
			{ [LAYOUT_COLUMN]: "0" },
			{ left: 0, top: 50, width: 200, height: 100 },
			blockRow("b", 0, 200, 55),
			blockRow("c", 0, 200, 100),
		),
		div(
			{ [LAYOUT_COLUMN]: "1" },
			{ left: 200, top: 50, width: 200, height: 100 },
			blockRow("d", 200, 200, 55),
		),
	);
	return div(
		{},
		{ left: 0, top: 0, width: 400, height: 220 },
		blockRow("a", 0, 400, 0, true),
		strip,
		blockRow("e", 0, 400, 160, true),
	);
}

describe("geometry", () => {
	const boxes = [
		{ left: 0, top: 0, width: 10, height: 40 },
		{ left: 0, top: 50, width: 10, height: 40 },
	];

	it("picks the gap before the first item whose middle is under the point", () => {
		expect(gapAt(boxes, -5)).toBe(0);
		expect(gapAt(boxes, 19)).toBe(0);
		expect(gapAt(boxes, 21)).toBe(1);
		expect(gapAt(boxes, 80)).toBe(2);
	});

	it("skips what is hidden, which has no height", () => {
		expect(gapAt([{ left: 0, top: 0, width: 0, height: 0 }, ...boxes], 10)).toBe(1);
	});

	it("reads a side quarter, else a half", () => {
		const b = { left: 0, top: 0, width: 100, height: 40 };
		expect(zoneAt(b, 10, 5)).toBe("left");
		expect(zoneAt(b, 90, 5)).toBe("right");
		expect(zoneAt(b, 50, 5)).toBe("top");
		expect(zoneAt(b, 50, 30)).toBe("bottom");
	});
});

describe("the spot under the pointer in a page", () => {
	const root = pageDom();

	it("is a gap above, between and under the items", () => {
		expect(spotIn(root, L, 200, -10)).toEqual({ kind: "gap", index: 0 });
		expect(spotIn(root, L, 200, 45)).toEqual({ kind: "gap", index: 1 });
		expect(spotIn(root, L, 200, 155)).toEqual({ kind: "gap", index: 2 });
		expect(spotIn(root, L, 200, 300)).toEqual({ kind: "gap", index: 3 });
	});

	it("is the gap above or under a block alone, by its halves", () => {
		expect(spotIn(root, L, 200, 10)).toEqual({ kind: "gap", index: 0 });
		expect(spotIn(root, L, 200, 30)).toEqual({ kind: "gap", index: 1 });
	});

	it("is beside a block alone on its box's side quarters", () => {
		expect(spotIn(root, L, 60, 10)).toEqual({
			kind: "side",
			block: "a",
			side: "left",
		});
		expect(spotIn(root, L, 340, 10)).toEqual({
			kind: "side",
			block: "a",
			side: "right",
		});
	});

	it("is the gap above or under a strip on its edges", () => {
		expect(spotIn(root, L, 100, 52)).toEqual({ kind: "gap", index: 1 });
		expect(spotIn(root, L, 100, 147)).toEqual({ kind: "gap", index: 2 });
	});

	it("is a spot in a strip's column, above or under a block, or the column's end", () => {
		const col = (column: number, index: number) => ({
			kind: "column",
			row: "b",
			column,
			index,
		});
		expect(spotIn(root, L, 100, 60)).toEqual(col(0, 0));
		expect(spotIn(root, L, 100, 90)).toEqual(col(0, 1));
		expect(spotIn(root, L, 100, 130)).toEqual(col(0, 2));
		expect(spotIn(root, L, 300, 60)).toEqual(col(1, 0));
		expect(spotIn(root, L, 300, 120)).toEqual(col(1, 1));
	});

	it("is only a gap where there are no sides, as in a list", () => {
		const rows: Row[] = ["a", "e"].map((id) => ({ kind: "block", block: id }));
		const list = div(
			{},
			{ left: 0, top: 0, width: 400, height: 220 },
			blockRow("a", 0, 400, 0, true),
			blockRow("e", 0, 400, 160, true),
		);
		expect(spotIn(list, rows, 60, 10, false)).toEqual({ kind: "gap", index: 0 });
		expect(spotIn(list, rows, 340, 190, false)).toEqual({ kind: "gap", index: 2 });
	});

	it("is beside a block of a strip on its box's side quarters", () => {
		expect(spotIn(root, L, 55, 60)).toEqual({
			kind: "side",
			block: "b",
			side: "left",
		});
		expect(spotIn(root, L, 345, 60)).toEqual({
			kind: "side",
			block: "d",
			side: "right",
		});
	});
});

describe("the mark a spot draws", () => {
	it("is a line above the item it lands before, or under the last", () => {
		expect(markOf({ kind: "gap", index: 0 }, L)).toEqual({ kind: "above", block: "a" });
		expect(markOf({ kind: "gap", index: 1 }, L)).toEqual({ kind: "strip", row: "b" });
		expect(markOf({ kind: "gap", index: 3 }, L)).toEqual({ kind: "end" });
	});

	it("is a line down a block's side, saying what it makes", () => {
		expect(markOf({ kind: "side", block: "a", side: "left" }, L)).toEqual({
			kind: "left",
			block: "a",
			hint: SIDE_BY_SIDE,
		});
		expect(markOf({ kind: "side", block: "d", side: "right" }, L)).toEqual({
			kind: "right",
			block: "d",
			hint: NEW_COLUMN,
		});
	});

	it("is a line above a column's block, or under its last", () => {
		const col = (column: number, index: number) => ({
			kind: "column" as const,
			row: "b",
			column,
			index,
		});
		expect(markOf(col(0, 1), L)).toEqual({ kind: "above", block: "c" });
		expect(markOf(col(0, 2), L)).toEqual({ kind: "below", block: "c" });
		expect(markOf(col(1, 1), L)).toEqual({ kind: "below", block: "d" });
	});
});

// -- Its own Page and the sidebar ---------------------------------------------

const was = document.elementFromPoint;
let under: Element | null = null;
beforeEach(() => {
	document.elementFromPoint = () => under;
});
afterEach(() => {
	document.elementFromPoint = was;
	document.body.replaceChildren();
	under = null;
});

describe("of many rows, only some drawn", () => {
	it("is a spot among all of them", () => {
		const drawn = pageDom();
		drawn.querySelector('[data-block="a"]')?.remove();
		expect(spotIn(drawn, L, 200, 45)).toEqual({ kind: "gap", index: 1 });
		expect(spotIn(drawn, L, 200, 190)).toEqual({ kind: "gap", index: 3 });
	});
});

describe("aiming within its page, onto another and onto the sidebar", () => {
	const a = { page: "p1", block: "a", leaves: true };
	let root: HTMLElement;
	let host: Root;

	/** A Page that takes drops, drawn as `L`. */
	function OnPage({
		page,
		can = {},
		above = [],
	}: {
		page: string;
		can?: Partial<Can>;
		above?: string[];
	}) {
		const ref = useRef<HTMLDivElement | null>(null);
		const all = { arrange: true, sides: true, append: true, insert: true, remove: true };
		useDropOn(ref, { page, above, layout: L, can: { ...all, ...can }, onDrop: () => {} });
		useLayoutEffect(() => {
			ref.current?.append(pageDom());
		}, []);
		return <div ref={ref} />;
	}

	const draw = (...pages: ReactNode[]) => act(() => host.render(pages));

	beforeEach(() => {
		root = document.createElement("div");
		document.body.append(root);
		host = createRoot(root);
	});
	afterEach(() => act(() => host.unmount()));

	/** Over a Block of the Page that is drawn as number `nr`. */
	const over = (id: string, nr = 0) => {
		under = root.children[nr].querySelector(`[data-block="${id}"]`);
	};

	/** A Cell in the sidebar. */
	function row(cell: string): HTMLElement {
		const label = document.createElement("span");
		div({ [CELL_ATTR]: cell }, { left: 0, top: 0, width: 200, height: 28 }, label);
		return label;
	}

	it("within its own page, aims at a side and at the strip it makes", () => {
		draw(<OnPage key="p1" page="p1" />);
		over("e");
		expect(aimAt(a, 340, 170)).toEqual({
			page: "p1",
			spot: { kind: "side", block: "e", side: "right" },
			mark: { kind: "right", block: "e", hint: SIDE_BY_SIDE },
			rows: [
				L[1],
				{
					kind: "strip",
					columns: [
						{ blocks: ["e"], share: 0.5 },
						{ blocks: ["a"], share: 0.5 },
					],
				},
			],
		});
	});

	it("aims at nothing where nothing would change, or where nothing can be moved", () => {
		draw(<OnPage key="p1" page="p1" />);
		over("a");
		expect(aimAt(a, 200, 10)).toBeNull();
		draw(<OnPage key="p1" page="p1" can={{ arrange: false, sides: false }} />);
		over("e");
		expect(aimAt(a, 340, 170)).toBeNull();
	});

	it("aims at another page as at its own, with the block in its rows", () => {
		draw(<OnPage key="p1" page="p1" />, <OnPage key="p2" page="p2" />);
		over("e", 1);
		const x = { ...a, block: "x" };
		expect(aimAt(x, 340, 170)).toMatchObject({
			page: "p2",
			mark: { kind: "right", block: "e", hint: SIDE_BY_SIDE },
			rows: [L[0], L[1], { kind: "strip", columns: [{ blocks: ["e"] }, { blocks: ["x"] }] }],
		});
		expect(aimAt(x, 100, 130)).toMatchObject({
			page: "p2",
			rows: [L[0], { columns: [{ blocks: ["b", "c", "x"] }, { blocks: ["d"] }] }, L[2]],
		});
	});

	it("aims at no page that takes none, and none that is inside the block", () => {
		const takes = (page: ReactNode, source = { ...a, block: "x" }) => {
			draw(page);
			over("e");
			const aim = aimAt(source, 340, 170);
			draw();
			return aim !== null;
		};
		expect(takes(<OnPage key="p2" page="p2" />)).toBe(true);
		expect(takes(<OnPage key="p2" page="p2" can={{ insert: false }} />)).toBe(false);
		expect(takes(<OnPage key="p2" page="p2" />, { ...a, block: "x", leaves: false })).toBe(false);
		expect(takes(<OnPage key="x" page="x" />)).toBe(false);
		expect(takes(<OnPage key="p2" page="p2" above={["p9", "x"]} />)).toBe(false);
	});

	it("onto a cell in the sidebar moves there, but not onto its own page or itself", () => {
		under = row("p2");
		expect(aimAt(a, 10, 10)).toEqual({ into: "p2", refused: null });
		expect(aimAt({ ...a, leaves: false }, 10, 10)).toBeNull();
		under = row("p1");
		expect(aimAt(a, 10, 10)).toEqual({ into: "p1", refused: ALREADY_HERE });
		under = row("a");
		expect(aimAt(a, 10, 10)).toBeNull();
	});
});

// -- A drag, end to end, on a drawn Page --------------------------------------

describe("a drag from page to page", () => {
	it("is marked and heard by the one it goes to, and not by the one it comes from", () => {
		const host = document.createElement("div");
		document.body.append(host);
		const root = createRoot(host);
		const space = openSpace({
			cells: [page("p"), block("a", "p"), page("q", ROOT, { kind: LIST }), block("x", "q")],
			opens: ["p", "q"],
		});
		const Shown = () => ["p", "q"].map((id) => <NodeView key={id} path={space.at(id) as Path} />);
		act(() =>
			root.render(
				<TooltipProvider>
					<Shown />
				</TooltipProvider>,
			),
		);
		const row = (id: string) => host.querySelector(`[data-block="${id}"]`) as HTMLElement;
		const pointer = (type: string, on: Element | null = null) =>
			act(() => {
				const event = new MouseEvent(type, { bubbles: true, button: 0, clientX: 90, clientY: 35 });
				(on ?? window).dispatchEvent(event);
			});
		place(row("x"), { left: 0, top: 0, width: 400, height: 40 });
		act(() => {
			row("a")
				.querySelector("[data-block-grip]")
				?.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, button: 0 }));
		});
		under = row("x");
		pointer("pointermove");
		const [p, q] = host.querySelectorAll("[data-page]");
		expect(dragNow()?.aim).toMatchObject({ page: "q", mark: { kind: "end" } });
		expect(q.querySelector("[class*=accent]")).not.toBeNull();
		expect(p.querySelector("[class*=accent]")).toBeNull();
		pointer("pointerup");
		expect(space.heard).toEqual([
			{
				at: space.at("q"),
				event: ARRANGEMENT.place,
				blocks: ["a"],
				spot: { after: "x" },
			},
		]);
		act(() => space.answer());
		act(() =>
			root.render(
				<TooltipProvider>
					<Shown />
				</TooltipProvider>,
			),
		);
		const held = [...host.querySelectorAll("[data-page]")].map((at) =>
			[...at.querySelectorAll<HTMLElement>("[data-block]")].map((r) => r.dataset.block),
		);
		expect(held).toEqual([[], ["x", "a"]]);
		act(() => root.unmount());
		space.close();
	});
});

describe("a drag off a block's grip", () => {
	let space: Space;
	let host: HTMLDivElement;
	let root: Root;

	const at = (type: string, x: number, y: number) =>
		new MouseEvent(type, { bubbles: true, button: 0, clientX: x, clientY: y });
	const row = (id: string) => host.querySelector(`[data-block="${id}"]`) as HTMLElement;
	const chip = () => document.querySelector<HTMLElement>("[data-drag-chip]");
	const on = (id: string) => {
		under = row(id).querySelector("[data-block-body]");
	};
	const press = (id: string, x: number, y: number) =>
		act(() => {
			row(id)
				.querySelector("[data-block-grip]")
				?.dispatchEvent(at("pointerdown", x, y));
		});
	const send = (event: Event) =>
		act(() => {
			window.dispatchEvent(event);
		});

	/** Lay a, b and c out one under another from `top`, 50 apart, the box of each inset. */
	const lay = (top = 0) => {
		for (const [i, id] of ["a", "b", "c"].entries()) {
			const box = { left: 0, top: top + 50 * i, width: 400, height: 40 };
			place(row(id), box);
			place(row(id).querySelector("[data-block-body]") as Element, {
				...box,
				left: 50,
				width: 300,
			});
		}
	};

	function open(rows: Row[] = []) {
		host = document.createElement("div");
		document.body.append(host);
		root = createRoot(host);
		space = openSpace({
			cells: [page("p", ROOT, { rows }), ...["a", "b", "c"].map((id) => block(id, "p"))],
			opens: ["p"],
		});
		act(() =>
			root.render(
				<TooltipProvider>
					<NodeView path={space.at("p") as Path} />
				</TooltipProvider>,
			),
		);
		lay();
	}

	afterEach(() => {
		act(() => root.unmount());
		space.close();
	});

	it("marks the drop, and sends the rows on release", () => {
		open();
		press("c", 0, 110);
		// Over the right quarter of a: beside it.
		on("a");
		send(at("pointermove", 330, 10));
		expect(space.heard).toEqual([]);
		expect(chip()?.textContent).toBe(BLOCK_CHIP);
		expect([chip()?.style.left, chip()?.style.top]).toEqual(["316px", "-4px"]);
		expect(row("a").textContent).toContain(SIDE_BY_SIDE);
		send(at("pointerup", 330, 10));
		expect(space.heard).toEqual([
			{
				at: space.at("p"),
				event: "arrangement.place",
				blocks: ["c"],
				spot: {
					rows: [
						{
							kind: "strip",
							columns: [
								{ blocks: ["a"], share: 0.5 },
								{ blocks: ["c"], share: 0.5 },
							],
						},
						{ kind: "block", block: "b" },
					],
				},
			},
		]);
		expect(row("a").textContent).not.toContain(SIDE_BY_SIDE);
		expect(chip()).toBeNull();

		act(() => space.answer());
		const columns = [...host.querySelectorAll(`[${LAYOUT_ROW}="a"] [${LAYOUT_COLUMN}]`)];
		expect(
			columns.map((c) =>
				[...c.querySelectorAll<HTMLElement>("[data-block]")].map((r) => r.dataset.block),
			),
		).toEqual([["a"], ["c"]]);
		expect(row("b").getAttribute(LAYOUT_ROW)).toBe("b");
		expect(row("a").hasAttribute(LAYOUT_ROW)).toBe(false);
	});

	it("onto a cell in the sidebar asks for the move", () => {
		open();
		press("c", 0, 110);
		under = div({ [CELL_ATTR]: "q" }, { left: 0, top: 0, width: 200, height: 28 });
		send(at("pointermove", 10, 10));
		send(at("pointerup", 10, 10));
		expect(space.heard).toMatchObject([{ event: "cell.move", cell: "c", into: "q", before: "" }]);
	});

	it("that never travels opens the menu and moves nothing", () => {
		open();
		press("b", 0, 0);
		send(at("pointerup", 1, 1));
		expect(space.heard).toEqual([]);
		expect(row("b").querySelector("[data-block-grip]")?.getAttribute("data-menu")).toBe("open");
	});

	it("aims again when what is under the pointer scrolls", () => {
		open();
		press("c", 0, 110);
		on("a");
		send(at("pointermove", 200, 5));
		expect(dragNow()?.aim).toMatchObject({ spot: { kind: "gap", index: 0 } });
		// All goes up by 50 under a still pointer: b is there now.
		lay(-50);
		on("b");
		act(() => {
			host.dispatchEvent(new Event("scroll"));
		});
		expect(dragNow()?.aim).toMatchObject({ spot: { kind: "gap", index: 1 } });
		send(new KeyboardEvent("keydown", { key: "Escape" }));
		// Gone with the drag: a scroll after it aims at nothing.
		act(() => {
			host.dispatchEvent(new Event("scroll"));
		});
		expect(dragNow()).toBeNull();
	});

	it("is dropped by Escape, and sends nothing", () => {
		open();
		press("c", 0, 110);
		on("a");
		send(at("pointermove", 200, 5));
		send(new KeyboardEvent("keydown", { key: "Escape" }));
		send(at("pointerup", 200, 5));
		expect(space.heard).toEqual([]);
		expect(chip()).toBeNull();
	});
});
