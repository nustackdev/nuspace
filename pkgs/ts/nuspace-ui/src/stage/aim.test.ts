// Where a drag over the stage lands, off the pointer, and what it takes of it.

import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Item, Link } from "../core/wire";
import { aimAt, type Box, edgeAt, inCenter, regionOf, type Shown } from "./aim";

const L = (cell: string): Link => ({ cell, params: {} });
const alone: Item = { id: "o", kind: "cell", original: L("a") };
const pair: Item = {
	id: "s",
	kind: "strip",
	columns: ["a", "b"].map((cell) => ({ panes: [{ share: 1, original: L(cell) }] })),
};
const onDesk = (item: Item): Shown => ({ kind: "item", desk: "d", item, focus: "a" });
const solo: Shown = { kind: "solo", cell: "a", params: {} };

let stage: HTMLElement;
const at = (el: Element, left: number, top: number, width: number, height: number) => {
	const box: Box = { left, top, width, height };
	el.getBoundingClientRect = () => box as DOMRect;
};
const text = (cell: string) => stage.querySelector(`[data-viewer=${cell}] p`) as Element;
const pane = (cell: string) => `<section data-viewer="${cell}"><p>x</p></section>`;

/** Two panes side by side, the second one past the end of what shows. */
beforeEach(() => {
	stage = document.createElement("div");
	stage.innerHTML = ["a", "b"].map((c) => `<div data-column="">${pane(c)}</div>`).join("");
	const [first, second] = stage.children;
	at(stage, 100, 50, 1000, 400);
	for (const el of [first, first.children[0]]) at(el, 100, 50, 600, 400);
	for (const el of [second, second.children[0]]) at(el, 700, 50, 600, 400);
	document.body.append(stage);
});
afterEach(() => stage.remove());

describe("the pointer", () => {
	it("picks an edge in the outer quarters of a pane, else a half", () => {
		const box = { left: 100, top: 50, width: 400, height: 200 };
		expect([edgeAt(box, 110, 60), edgeAt(box, 199, 240)]).toEqual(["left", "left"]);
		expect([edgeAt(box, 490, 60), edgeAt(box, 401, 240)]).toEqual(["right", "right"]);
		expect([edgeAt(box, 300, 149), edgeAt(box, 300, 151)]).toEqual(["top", "bottom"]);
	});

	it("picks the middle of the stage, never too small to hit", () => {
		const box = { left: 0, top: 0, width: 1000, height: 200 };
		expect(inCenter(box, 549, 100)).toBe(true);
		expect(inCenter(box, 551, 100)).toBe(false);
		expect(inCenter(box, 500, 131)).toBe(true);
		expect(inCenter(box, 500, 133)).toBe(false);
	});

	it("aims by what the stage shows", () => {
		expect(aimAt(onDesk(pair), text("b"), 710, 60, stage)).toEqual({
			kind: "strip",
			desk: "d",
			item: "s",
			drop: { cell: "b", edge: "left" },
		});
		expect(aimAt(onDesk(alone), text("a"), 300, 60, stage)).toEqual({
			kind: "onto",
			desk: "d",
			item: "o",
			edge: "top",
		});
		expect(aimAt(solo, text("a"), 300, 440, stage)).toEqual({ kind: "beside", edge: "bottom" });
		expect(aimAt(solo, text("a"), 600, 250, stage)).toEqual({ kind: "full" });
		expect(aimAt({ kind: "desk", desk: "d" }, stage, 600, 250, stage)).toEqual({
			kind: "end",
			desk: "d",
		});
		// Off every pane.
		expect(aimAt(onDesk(pair), stage, 0, 0, stage)).toBeNull();
	});
});

it("draws half of the column or the pane, all of what refuses, and never past what shows", () => {
	const region = (x: number, y: number, cell: string, refused = false) => {
		const aim = aimAt(onDesk(pair), text(cell), x, y, stage);
		return aim && regionOf(aim, text(cell), stage, refused);
	};
	expect(region(110, 60, "a")).toEqual({ left: 0, top: 0, width: 300, height: 400 });
	expect(region(690, 60, "a")).toEqual({ left: 300, top: 0, width: 300, height: 400 });
	expect(region(400, 440, "a")).toEqual({ left: 0, top: 200, width: 600, height: 200 });
	expect(region(110, 60, "a", true)).toEqual({ left: 0, top: 0, width: 600, height: 400 });
	expect(region(1290, 60, "b")).toEqual({ left: 900, top: 0, width: 100, height: 400 });
	expect(region(600, 250, "a")).toEqual({ left: 0, top: 0, width: 1000, height: 400 });
});
