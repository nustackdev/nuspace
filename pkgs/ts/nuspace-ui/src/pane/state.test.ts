// A pane node's writes: each state write lands beside the others, in any
// order, and none needs a plane id. How an absent pane draws is ./Absent.test.tsx.

import { describe, expect, it } from "vitest";
import { LOCAL } from "../core/local";
import { type PlaneInfo, runState } from "../plane/info";
import { EMPTY_EDITOR } from "../plane/state";
import type { Cell, Layout } from "../plane/types";
import { applyPaneWrite, panePath } from "./state";

const HEAD = {
	op: "set_head",
	title: "P",
	icon: "emoji:🌱",
	system: false,
	editable: true,
	width: "board",
	viewer: "inspector",
};
const cell = (id: string) => ({ id, name: id, source: "", draws: true, classes: [] });

describe("a pane node", () => {
	it("lives under the viewer, at panes/<pane id>", () => {
		expect(panePath(["shell", "viewer"], "p")).toEqual(["shell", "viewer", "panes", "p"]);
	});

	it("takes its head with the flat fields folded into meta", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, HEAD);
		expect(props.head).toEqual({
			title: "P",
			system: false,
			meta: { editable: true, width: "board", icon: "emoji:🌱" },
			viewer: "inspector",
		});
		applyPaneWrite(props, { ...HEAD, viewer: undefined });
		expect((props.head as { viewer: string }).viewer).toBe("web");
	});

	const order = (...ids: string[]) => ({
		op: "set_order",
		cells: ids.map((id) => ({ id, name: `n-${id}` })),
		layout: [],
	});
	const loaded = (...ids: string[]) => ({ op: "set_loaded", cells: ids });
	const body = (id: string, source = "") => ({ op: "set_cell", cell: { ...cell(id), source } });
	const status = (id: string, state: string, error = "") => ({
		op: "set_cell_status",
		status: { cell_id: id, state, error, run: { id: `x-${id}`, version: 1, started_at: 5 } },
	});
	const ids = (props: Record<string, unknown>) => (props.cells as Cell[]).map((c) => c.id);
	const marks = (props: Record<string, unknown>) =>
		(props.cells as Cell[]).map((c) => (c.loaded ? c.id : `(${c.id})`));

	it("draws nothing until the order, the loaded set and every loaded cell's row landed", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order("a", "b", "c"));
		expect(props.cells).toBeUndefined();
		applyPaneWrite(props, loaded("a", "b"));
		expect(props.cells).toBeUndefined();
		applyPaneWrite(props, body("a"));
		expect(props.cells).toBeUndefined();
		applyPaneWrite(props, body("b"));
		expect(marks(props)).toEqual(["a", "b", "(c)"]);
		expect((props.cells as Cell[]).map((c) => c.name)).toEqual(["n-a", "n-b", "n-c"]);
		expect((props.layout as Layout).body).toEqual([
			{ kind: "cell", cell: "a" },
			{ kind: "cell", cell: "b" },
			{ kind: "cell", cell: "c" },
		]);
	});

	it("draws a cell not loaded as a bare row by name, nothing else on it", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order("a"));
		applyPaneWrite(props, loaded());
		const [a] = props.cells as Cell[];
		expect(a).toMatchObject({ id: "a", name: "n-a", loaded: false, source: "", draws: null });
		expect(a.status.state).toBe("idle");
		expect(a.run).toBeNull();
		// A row landing for a cell not loaded is kept, not drawn.
		applyPaneWrite(props, body("a", "x = 1"));
		expect((props.cells as Cell[])[0].loaded).toBe(false);
	});

	it("reads a row's fabrics as whether it draws, and its stamps in ms", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order("a", "b"));
		applyPaneWrite(props, loaded("a", "b"));
		applyPaneWrite(props, {
			op: "set_cell",
			cell: { id: "a", fabrics: ["ui"], spec: "t.text", version: 3, created_at: 10 },
		});
		applyPaneWrite(props, { op: "set_cell", cell: { id: "b", fabrics: [] } });
		const [a, b] = props.cells as Cell[];
		expect(a).toMatchObject({ draws: true, spec: "t.text", version: 3, createdAt: 10_000 });
		expect(b.draws).toBe(false);
	});

	it("keeps a loaded cell's row landing before its order, and draws it once listed", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order());
		applyPaneWrite(props, loaded("new"));
		expect(props.cells).toEqual([]);
		applyPaneWrite(props, body("new", "x = 1"));
		expect(props.cells).toEqual([]);
		applyPaneWrite(props, order("new"));
		expect((props.cells as Cell[])[0]).toMatchObject({
			id: "new",
			name: "n-new",
			source: "x = 1",
			loaded: true,
		});
	});

	it("drops what it kept of a cell that unloads; a late write of one is not drawn", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order("a", "b"));
		applyPaneWrite(props, loaded("a", "b"));
		applyPaneWrite(props, body("a"));
		applyPaneWrite(props, body("b"));
		applyPaneWrite(props, status("b", "running"));
		applyPaneWrite(props, loaded("a"));
		expect(marks(props)).toEqual(["a", "(b)"]);
		expect(props.byId).not.toHaveProperty("b");
		expect(props.statuses).not.toHaveProperty("b");
		applyPaneWrite(props, body("b", "late"));
		expect(marks(props)).toEqual(["a", "(b)"]);
		// Leaving the order drops the row from the cells too.
		applyPaneWrite(props, order("a"));
		expect(ids(props)).toEqual(["a"]);
	});

	it("keeps statuses and runs by cell and folds them in, whichever lands first", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, status("a", "running"));
		applyPaneWrite(props, order("a", "b"));
		applyPaneWrite(props, loaded("a", "b"));
		applyPaneWrite(props, body("a"));
		applyPaneWrite(props, body("b"));
		const states = () => (props.cells as Cell[]).map((c) => c.status.state);
		expect(states()).toEqual(["running", "idle"]);
		expect((props.cells as Cell[])[0].run).toMatchObject({ id: "x-a", startedAt: 5000 });
		applyPaneWrite(props, status("a", "failed", "boom"));
		applyPaneWrite(props, status("b", "stopped"));
		expect(states()).toEqual(["failed", "stopped"]);
		expect((props.cells as Cell[])[0].status.error).toBe("boom");
		// A head reshipped leaves the cells as they are: a rename is no cell write.
		const cells = props.cells;
		applyPaneWrite(props, { ...HEAD, title: "Q" });
		expect(props.cells).toBe(cells);
	});

	it("keeps an untouched cell's object when another cell's write lands", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, order("a", "b"));
		applyPaneWrite(props, loaded("a", "b"));
		applyPaneWrite(props, body("a"));
		applyPaneWrite(props, body("b"));
		const [a] = props.cells as Cell[];
		applyPaneWrite(props, body("b", "y = 2"));
		applyPaneWrite(props, status("b", "running"));
		expect((props.cells as Cell[])[0]).toBe(a);
		expect((props.cells as Cell[])[1].source).toBe("y = 2");
	});

	it("prunes its editor state of cells that went", () => {
		const props: Record<string, unknown> = {
			[LOCAL]: { ...EMPTY_EDITOR, selected: ["a", "b"], editing: ["b"] },
		};
		applyPaneWrite(props, order("a"));
		expect(props[LOCAL]).toMatchObject({ selected: ["a"], editing: [] });
	});

	it("keeps its trail apart from the head, either first", () => {
		const props: Record<string, unknown> = {};
		const trail = [
			{ id: "a", title: "A", icon: "lucide:book" },
			{ id: "b", title: "B" },
			{ title: "x" },
		];
		applyPaneWrite(props, { op: "set_trail", trail });
		applyPaneWrite(props, HEAD);
		expect(props.trail).toEqual([
			{ id: "a", title: "A", icon: "lucide:book" },
			{ id: "b", title: "B", icon: "" },
		]);
	});

	it("goes absent in place of its head, and a head brings it back", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, HEAD);
		applyPaneWrite(props, { op: "set_absent", reason: "missing" });
		expect(props.absent).toBe("missing");
		expect(props.head).toBeUndefined();
		applyPaneWrite(props, HEAD);
		expect(props.absent).toBeUndefined();
		expect((props.head as { title: string }).title).toBe("P");
	});

	it("drops an unknown absent reason and an unknown op", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, { op: "set_absent", reason: "odd" });
		applyPaneWrite(props, { op: "set_plane", title: "old" });
		expect(props).toEqual({});
	});

	it("keeps follow, and a scroll command until a new seq replaces it", () => {
		const props: Record<string, unknown> = {};
		applyPaneWrite(props, { op: "set_follow", follow: "bottom" });
		expect(props.follow).toBe("bottom");
		applyPaneWrite(props, { op: "set_follow", follow: "odd" });
		expect(props.follow).toBe("none");
		applyPaneWrite(props, { op: "scroll", to: "top", cell_id: "", smooth: false, seq: "s1" });
		const first = props.scroll;
		expect(first).toEqual({ to: "top", cellId: "", smooth: false, seq: "s1" });
		applyPaneWrite(props, { op: "scroll", to: "bottom", cell_id: "", smooth: false, seq: "s1" });
		expect(props.scroll).toBe(first);
		applyPaneWrite(props, { op: "scroll", to: "cell", cell_id: "c1", smooth: true, seq: "s2" });
		expect(props.scroll).toEqual({ to: "cell", cellId: "c1", smooth: true, seq: "s2" });
	});

	it("keeps a plane info answer, its run read as a state like a cell's", () => {
		const props: Record<string, unknown> = {};
		const run = (r: Record<string, unknown>) => {
			applyPaneWrite(props, {
				op: "set_plane_info",
				info: {
					plane_id: "p1",
					label: "Jobs",
					prog: "nu.Noop()",
					classes: ["jobs"],
					cells: 3,
					children: 1,
					run: r,
				},
			});
			const info = props.planeInfo as PlaneInfo;
			return runState(info.run);
		};
		expect(run({ id: "" })).toBe("idle");
		expect(props.planeInfo).toMatchObject({
			planeId: "p1",
			label: "Jobs",
			prog: "nu.Noop()",
			classes: ["jobs"],
			cells: 3,
			children: 1,
		});
		expect(run({ id: "r", created_at: 1 })).toBe("starting");
		expect(run({ id: "r", started_at: 2 })).toBe("running");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "failed" })).toBe("failed");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "lost" })).toBe("failed");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "killed" })).toBe("stopped");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "cancelled" })).toBe("stopped");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "revoked" })).toBe("stopped");
		expect(run({ id: "r", started_at: 2, ended_at: 3, exit: "ok" })).toBe("idle");
	});
});
