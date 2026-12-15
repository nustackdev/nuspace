// What a change costs on screen: a write about one cell renders that cell's
// frame and no other, and never the plane; a write about an id the plane
// does not show renders none; and a selection renders only the cells it
// names. Counted at each frame's body (`ProgramCell`), which a frame renders
// whenever it does, and at the plane's read of its cells, once per render.

import { act } from "react";
import { describe, expect, it, vi } from "vitest";
import { spaceOp } from "../../space/testing";
import { cell, render, SLOT, SLOT_ID } from "./plane.testing";
import { patchEditor } from "./state";

const renders = vi.hoisted(() => new Map<string, number>());

vi.mock("../../cellframe/Program", async (load) => {
	const real = await load<typeof import("../../cellframe/Program")>();
	return {
		...real,
		ProgramCell: (props: Parameters<typeof real.ProgramCell>[0]) => {
			const id = props.uiPath.at(-1) ?? "";
			renders.set(id, (renders.get(id) ?? 0) + 1);
			return real.ProgramCell(props);
		},
	};
});

const planeRenders = vi.hoisted(() => ({ count: 0 }));

vi.mock("./cells", async (load) => {
	const real = await load<typeof import("./cells")>();
	return {
		...real,
		usePlaneCells: (...a: Parameters<typeof real.usePlaneCells>) => {
			planeRenders.count += 1;
			return real.usePlaneCells(...a);
		},
	};
});

const many = Array.from({ length: 40 }, (_, i) => cell(`c${i}`));
const rendered = () => [...renders.keys()].sort();
const clear = () => {
	renders.clear();
	planeRenders.count = 0;
};

describe("a change on a plane of many cells", () => {
	it("renders the one cell a status is about", () => {
		render(many);
		clear();
		act(() => spaceOp("set_status", { slot: SLOT_ID, id: "c7", state: "failed", error: "boom" }));
		expect(rendered()).toEqual(["c7"]);
		expect(planeRenders.count).toBe(0);
	});

	it("renders the one cell a row is about, and none for an id it does not show", () => {
		render(many);
		clear();
		act(() =>
			spaceOp("set_nodes", {
				nodes: [{ id: "elsewhere", kind: "cell", name: "x", parent: "p9", source: "" }],
			}),
		);
		expect(rendered()).toEqual([]);
		act(() =>
			spaceOp("set_nodes", {
				nodes: [{ id: "c3", kind: "cell", name: "renamed", parent: "p1", source: "x = 1" }],
			}),
		);
		expect(rendered()).toEqual(["c3"]);
		expect(planeRenders.count).toBe(0);
	});

	it("renders only the cells a selection names", () => {
		render(many);
		clear();
		act(() => patchEditor(SLOT, { selected: ["c1", "c2"], anchor: "c1" }));
		expect(rendered()).toEqual(["c1", "c2"]);
	});
});
