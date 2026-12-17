// The space store's ops, its watches and SpaceRef's sends: one tree node per
// row, every write keyed so many writers never collide, each row fed only
// while a reader holds it (counted across the tab, told 0 to 1 and 1 to 0
// only, again on a new session), and every core op one watch gated event on
// the space node.

import { type NodeCtx, OPS, type TreeFrame } from "@nustackdev/ui-core";
import { flushOutbox, register, tree } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { listIds } from "../core/lists";
import { heardWatches } from "../core/watched";
import { ask, canSend, placeNode, renameNode, send } from "./ref";
import {
	applySpaceOp,
	branchPath,
	cellKey,
	entryKey,
	onDropped,
	planeKey,
	planeNode,
	readRow,
	rowPath,
	runKey,
	SPACE,
	SpaceRef,
	useEntry,
	useNode,
	usePlaneNode,
	WATCH_DEBOUNCE_MS,
	watches,
	watchesRow,
	watchRow,
} from "./store";
import { mountSpace, seedNodes, spaceOp } from "./testing";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const nodeRow = (id: string, extra: Record<string, unknown> = {}) => ({
	id,
	kind: "plane",
	classes: [],
	icon: "",
	spec: "",
	system: false,
	draws: null,
	...extra,
});

const setNodes = (rows: Record<string, unknown>[]) =>
	spaceOp("set_rows", { table: "nodes", rows: Object.fromEntries(rows.map((r) => [r.id, r])) });

const listen = (path: string[]) => {
	const heard = vi.fn();
	const off = tree.subscribe(path, heard);
	return { heard, off };
};

describe("the keys", () => {
	it("spells a plane's permalink by its id, a cell's by its plane and its id", () => {
		expect(planeKey("p")).toBe("/@p");
		expect(cellKey("p", "c")).toBe("/@p/@c");
		expect(entryKey("p", "c", "cell")).toBe("/@p/@c");
		expect(entryKey("space", "p", "plane")).toBe("/@p");
		expect(runKey("r1")).toBe("r1");
		expect(runKey("r1", "c")).toBe("r1 › c");
		expect(runKey("r1", "b", "x")).toBe("r1 › b › x");
		expect(runKey("", "c")).toBe("");
	});
});

describe("the space store's ops", () => {
	beforeEach(() => mountSpace());
	afterEach(() => tree.remove([]));

	it("keeps each row at <space>/<table>/<key>", () => {
		setNodes([nodeRow("a", { classes: ["web"] })]);
		spaceOp("set_rows", {
			table: "entries",
			rows: { "/@a": { node: "a", parent: "space", name: "notes", path: "/notes" } },
		});
		expect(tree.getIn(rowPath("nodes", "a"))?.props.row).toMatchObject({ classes: ["web"] });
		expect(readRow("entries", "/@a")).toMatchObject({ key: "/@a", name: "notes", path: "/notes" });
		expect(planeNode("a")).toMatchObject({
			id: "a",
			name: "notes",
			title: "notes",
			classes: ["web"],
		});
	});

	it("keeps the object of a row that did not move, and wakes only the readers of the one that did", () => {
		setNodes([nodeRow("a"), nodeRow("b")]);
		const a = readRow("nodes", "a");
		const b = readRow("nodes", "b");
		const onA = listen(rowPath("nodes", "a"));
		const onB = listen(rowPath("nodes", "b"));
		setNodes([nodeRow("a")]);
		expect(readRow("nodes", "a")).toBe(a);
		expect(onA.heard).not.toHaveBeenCalled();
		setNodes([nodeRow("a", { icon: "x" })]);
		expect(readRow("nodes", "a")).not.toBe(a);
		expect(readRow("nodes", "b")).toBe(b);
		expect(onA.heard).toHaveBeenCalled();
		expect(onB.heard).not.toHaveBeenCalled();
		onA.off();
		onB.off();
	});

	it("takes a run's state, and reads one it does not know as idle", () => {
		spaceOp("set_rows", {
			table: "runs",
			rows: { r1: { node: "c", entry: "/@p/@c", state: "failed", error: "boom", started: 1 } },
		});
		spaceOp("set_rows", { table: "runs", rows: { r2: { state: "lost" } } });
		expect(readRow("runs", "r1")).toMatchObject({
			state: "failed",
			error: "boom",
			started: 1,
			ended: null,
		});
		expect(readRow("runs", "r2")?.state).toBe("idle");
	});

	it("drops a row: marked gone while held, let go when not", () => {
		setNodes([nodeRow("a"), nodeRow("b")]);
		const off = watchRow("nodes", "a");
		const heard = vi.fn();
		const stop = onDropped(heard);
		spaceOp("drop_rows", { table: "nodes", keys: ["a", "b"] });
		expect(readRow("nodes", "a")).toBeNull();
		expect(tree.getIn(rowPath("nodes", "a"))?.props.gone).toBe(true);
		expect(tree.getIn(rowPath("nodes", "b"))).toBeNull();
		expect(heard).toHaveBeenCalledWith("nodes", ["a", "b"]);
		// Set again, it is back.
		setNodes([nodeRow("a")]);
		expect(tree.getIn(rowPath("nodes", "a"))?.props.gone).toBe(false);
		stop();
		off();
		watches.reset();
	});

	it("tells an entry landing removed as a drop", () => {
		const heard = vi.fn();
		const stop = onDropped(heard);
		spaceOp("set_rows", { table: "entries", rows: { "/@p/@c": { node: "c", removed: true } } });
		expect(heard).toHaveBeenCalledWith("entries", ["/@p/@c"]);
		stop();
	});

	it("refuses a table it does not know, and skips a row it cannot read", () => {
		expect(applySpaceOp(SPACE, "set_rows", { table: "lens", rows: {} })).toBe("no table lens");
		setNodes([nodeRow("x", { kind: "lens" })]);
		expect(readRow("nodes", "x")).toBeNull();
	});

	it("keeps child planes by parent, by change", () => {
		spaceOp("tree.insert", { parent: "space", ids: ["a", "b"], after: "" });
		spaceOp("tree.insert", { parent: "space", ids: ["c"], after: "a" });
		spaceOp("tree.remove", { parent: "space", ids: ["b"] });
		spaceOp("tree.more", { parent: "space", more: true });
		expect(listIds(branchPath("space"))).toEqual(["a", "c"]);
		expect(tree.getIn(branchPath("space"))?.props.more).toBe(true);
		spaceOp("tree.clear", { parent: "space" });
		expect(listIds(branchPath("space"))).toEqual([]);
		// A clear takes the branch's node: a closed branch keeps nothing.
		expect(tree.getIn(branchPath("space"))).toBeNull();
	});

	it("takes the same op as its own frame or as a write naming it", () => {
		const ctx = (op: string): NodeCtx => ({
			send: () => {},
			path: SPACE,
			node: tree.getIn(SPACE) as never,
			frame: { op, ref: SPACE } as TreeFrame,
			store: tree,
			update: (mutate: (p: Record<string, unknown>) => void) => {
				const props = { ...(tree.getIn(SPACE)?.props ?? {}) };
				mutate(props);
				tree.setProps(SPACE, props);
			},
		});
		SpaceRef.handlers?.set_rows(ctx("set_rows"), { table: "nodes", rows: { a: nodeRow("a") } });
		SpaceRef.handlers?.write(ctx("write"), {
			op: "set_rows",
			table: "nodes",
			rows: { b: nodeRow("b") },
		});
		expect(readRow("nodes", "a")?.id).toBe("a");
		expect(readRow("nodes", "b")?.id).toBe("b");
	});
});

describe("the watches", () => {
	let sent: TreeFrame[] = [];
	/** The `watch` events sent, as `[table, key, on]`. */
	const watched = () => {
		flushOutbox();
		return sent
			.flatMap((f) =>
				f.op === OPS.batch
					? (f.payload as [unknown, Record<string, unknown>][]).map(([, p]) => p)
					: [f.payload as Record<string, unknown>],
			)
			.filter((p) => p.event === "watch")
			.map(({ table, key, on }) => [table, key, on]);
	};
	const settle = () => act(() => vi.advanceTimersByTime(WATCH_DEBOUNCE_MS + 1));

	beforeEach(() => {
		vi.useFakeTimers();
		sent = [];
		tree.setSender((f) => sent.push(f));
		mountSpace();
		tree.watch(SPACE, "watch");
		heardWatches();
	});
	afterEach(() => {
		watches.reset();
		tree.setSender(null);
		tree.unwatchAll();
		heardWatches();
		tree.remove([]);
		vi.useRealTimers();
	});

	function Reader({ id }: { id: string }) {
		useNode(id);
		return null;
	}

	it("sends one watch for two users of one key, on the first and off with the last", () => {
		const root = createRoot(document.createElement("div"));
		act(() =>
			root.render(
				<>
					<Reader id="a" />
					<Reader id="a" />
				</>,
			),
		);
		settle();
		expect(watched()).toEqual([["nodes", "a", true]]);
		act(() => root.render(<Reader id="a" />));
		settle();
		expect(watched()).toHaveLength(1);
		act(() => root.render(null));
		settle();
		expect(watched()).toEqual([
			["nodes", "a", true],
			["nodes", "a", false],
		]);
	});

	it("gathers a burst into one frame, in order, and sends nothing for a key held and let go inside it", () => {
		const offs = [watchRow("nodes", "a"), watchRow("entries", "/@a"), watchRow("runs", "r1 › c")];
		watchRow("sources", "a")();
		settle();
		expect(sent).toHaveLength(1);
		expect(watched()).toEqual([
			["nodes", "a", true],
			["entries", "/@a", true],
			["runs", "r1 › c", true],
		]);
		for (const off of offs) off();
	});

	it("lets a row go as its watch goes", () => {
		const off = watchRow("nodes", "a");
		settle();
		setNodes([nodeRow("a")]);
		off();
		expect(readRow("nodes", "a")).not.toBeNull();
		settle();
		expect(readRow("nodes", "a")).toBeNull();
	});

	it("keeps what it owes while the server does not listen, and sends it once it does", () => {
		tree.unwatchAll();
		heardWatches();
		const off = watchRow("nodes", "a");
		settle();
		expect(watched()).toEqual([]);
		tree.watch(SPACE, "watch");
		heardWatches();
		expect(watched()).toEqual([["nodes", "a", true]]);
		off();
	});

	it("sends every held key again for a new session", () => {
		const offs = [watchRow("nodes", "a"), watchRow("entries", "/@a")];
		settle();
		expect(watched()).toHaveLength(2);
		// The socket drops: the new session watches afresh.
		tree.unwatchAll();
		heardWatches();
		tree.watch(SPACE, "watch");
		heardWatches();
		expect(watched().slice(2)).toEqual([
			["nodes", "a", true],
			["entries", "/@a", true],
		]);
		for (const off of offs) off();
	});
});

describe("the readers", () => {
	afterEach(() => {
		watches.reset();
		tree.remove(SPACE);
	});

	it("re-render on their own row and on no other", () => {
		mountSpace();
		setNodes([nodeRow("a"), nodeRow("b")]);
		const seen = vi.fn();
		function Reader() {
			seen(useNode("a")?.icon);
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		expect(seen).toHaveBeenCalledTimes(1);
		act(() => setNodes([nodeRow("b", { icon: "b2" })]));
		expect(seen).toHaveBeenCalledTimes(1);
		act(() => setNodes([nodeRow("a", { icon: "a2" })]));
		expect(seen).toHaveBeenLastCalledWith("a2");
		act(() => root.unmount());
	});

	it("join a plane's node and entry, the same object while neither moves", () => {
		mountSpace();
		seedNodes([{ id: "p", name: "notes", icon: "x", parent: "space" }]);
		const seen: unknown[] = [];
		function Reader() {
			seen.push(usePlaneNode("p"));
			useEntry(cellKey("p", "c"));
			return null;
		}
		const root = createRoot(document.createElement("div"));
		act(() => root.render(<Reader />));
		act(() =>
			spaceOp("set_rows", { table: "entries", rows: { "/@p/@c": { node: "c", name: "c" } } }),
		);
		expect(seen).toHaveLength(2);
		expect(seen[1]).toBe(seen[0]);
		expect(seen[0]).toMatchObject({ id: "p", name: "notes", icon: "x", parent: "space" });
		expect(watchesRow("nodes", "p")).toBe(true);
		expect(watchesRow("entries", planeKey("p"))).toBe(true);
		act(() => root.unmount());
		expect(watchesRow("nodes", "p")).toBe(false);
	});
});

describe("SpaceRef's sends", () => {
	let sent: TreeFrame[] = [];
	beforeEach(() => {
		sent = [];
		tree.setSender((f) => sent.push(f));
		mountSpace();
	});
	afterEach(() => {
		tree.setSender(null);
		tree.unwatchAll();
		tree.setWatchAll(false);
		tree.remove(SPACE);
	});

	it("sends nothing the server does not watch", () => {
		send("move", { id: "a", parent: "p" });
		flushOutbox();
		expect(sent).toEqual([]);
		expect(canSend("move")).toBe(false);
	});

	it("sends one event per core op on the space node, once watched", () => {
		tree.watch(SPACE, "move");
		tree.watch(SPACE, "transfer");
		placeNode("a", "p", "p", { before: "b" });
		placeNode("a", "p", "q");
		flushOutbox();
		expect(sent).toEqual([
			{
				op: OPS.notify,
				ref: SPACE,
				payload: { event: "move", id: "a", parent: "p", before: "b" },
			},
			{ op: OPS.notify, ref: SPACE, payload: { event: "transfer", id: "a", parent: "p", to: "q" } },
		]);
	});

	it("renames at once in the store, then sends the rename", () => {
		tree.setWatchAll(true);
		seedNodes([{ id: "a", name: "a", parent: "p" }]);
		renameNode("a", "p", "notes");
		expect(planeNode("a")).toMatchObject({ name: "notes", title: "notes" });
		flushOutbox();
		expect(sent.map((f) => f.payload)).toEqual([
			{ event: "rename", id: "a", parent: "p", name: "notes" },
		]);
	});

	it("asks under a token, and hands the answer to the asker once", () => {
		tree.setWatchAll(true);
		const then = vi.fn();
		ask("info", { id: "a", slot: "s1" }, then);
		flushOutbox();
		const token = (sent[0].payload as { token: string }).token;
		expect(sent.map((f) => f.payload)).toEqual([{ event: "info", id: "a", slot: "s1", token }]);
		spaceOp("answer", { token, value: { id: "a", cells: 3 } });
		spaceOp("answer", { token, value: { id: "a", cells: 4 } });
		expect(then).toHaveBeenCalledExactlyOnceWith({ id: "a", cells: 3 });
	});

	it("tells an ask still waiting when the session ends, and keeps no answer", () => {
		tree.setWatchAll(true);
		register("SpaceRef", SpaceRef);
		const then = vi.fn();
		ask("targets", {}, then);
		tree.remove([]);
		expect(then).toHaveBeenCalledExactlyOnceWith(undefined);
	});

	it("answers an ask nobody listens to at once with nothing, and keeps no waiter", () => {
		const then = vi.fn();
		ask("targets", {}, then);
		expect(then).toHaveBeenCalledExactlyOnceWith(undefined);
		flushOutbox();
		expect(sent).toEqual([]);
		// A stray answer later finds no one.
		spaceOp("answer", { token: "t1", value: {} });
		expect(then).toHaveBeenCalledOnce();
	});
});
