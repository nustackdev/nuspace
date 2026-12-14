// The browser side of desks and roles: a feed lands in the router (older
// shape desks skipped), a desk op goes out as a create for a desk the server
// does not have yet and as what changed after (a rename, item writes, every
// desk of one tick in one write), a closed desk goes out as a delete, and a
// role as its op.

import { beforeEach, describe, expect, it, vi } from "vitest";
import { dropOn } from "../desk/dnd";
import type { Desk } from "../desk/model";
import {
	applyDesksWrite,
	currentRoles,
	deleteDesk,
	deskOrder,
	itemsWrite,
	moveDesk,
	resetDesks,
	setRole,
} from "./desks";
import { shipDesks } from "./desks.testing";
import {
	closeDesk,
	createDesk,
	currentRoute,
	currentRoutes,
	ensureLanding,
	knownDesks,
	renameDesk,
	resetRouter,
} from "./router";
import { notifyOp } from "./wire";

vi.mock("./wire", () => ({ notifyOp: vi.fn() }));

const AT = ["shell", "desks"];
const DESK = "desk0001";
const STRIP = "strip1";

/** A desk of one strip, one column per plane. */
function row(...planes: string[]): Desk {
	return {
		name: "Row",
		items: [
			{
				id: STRIP,
				kind: "strip",
				columns: planes.map((plane) => ({
					panes: [{ share: 1, original: { plane, params: {} } }],
				})),
			},
		],
	};
}

const roles = () =>
	applyDesksWrite(AT, { op: "set_roles", roles: { home: "p_home", settings: "", search: "" } });

const sent = () => vi.mocked(notifyOp).mock.calls.map(([path, op, args]) => ({ path, op, args }));

beforeEach(() => {
	resetRouter();
	resetDesks();
	vi.mocked(notifyOp).mockClear();
	window.history.replaceState(null, "", "/");
});

describe("feed in", () => {
	it("hands each desk to the router, read whole", () => {
		roles();
		shipDesks(AT, { [DESK]: row("a", "b"), junk: 3 });
		expect(knownDesks()).toEqual({ [DESK]: row("a", "b") });
		window.history.replaceState(null, "", `/d/${DESK}/${STRIP}`);
		expect(currentRoutes()).toEqual(["a", "b"]);
	});

	it("skips a desk stored in an older shape", () => {
		const columns = [{ width: 1, panes: [{ plane: "a", share: 1, params: {} }] }];
		const older = {
			desk0002: { name: "Old", strips: [{ columns }] },
			desk0003: { name: "Flat", columns },
		};
		shipDesks(AT, { [DESK]: row("a", "b"), ...older });
		expect(knownDesks()).toEqual({ [DESK]: row("a", "b") });
	});

	it("keeps the shipped order, an id with no desk yet skipped, a create before its echo after, a closed desk out", () => {
		const desks = { desk0003: row("c"), [DESK]: row("a"), desk0002: row("b") };
		shipDesks(AT, desks, ["desk0002", DESK, "gone0000", "desk0003"]);
		expect(deskOrder()).toEqual(["desk0002", DESK, "desk0003"]);
		const id = createDesk();
		expect(deskOrder()).toEqual(["desk0002", DESK, "desk0003", id]);
		closeDesk(DESK);
		expect(deskOrder()).toEqual(["desk0002", "desk0003", id]);
		// The new desk's create is not echoed yet: it stays, after the shipped order.
		shipDesks(AT, { [DESK]: row("a") }, [DESK]);
		expect(deskOrder()).toEqual([DESK, id]);
	});

	it("replaces what it had: a desk gone from the feed is gone", () => {
		shipDesks(AT, { [DESK]: row("a", "b") });
		shipDesks(AT, {});
		expect(knownDesks()).toEqual({});
	});

	it("takes the shipped desk as the truth, over this tab's own move", () => {
		roles();
		shipDesks(AT, { [DESK]: row("a", "b") });
		window.history.replaceState(null, "", `/d/${DESK}/${STRIP}`);
		dropOn(
			{ kind: "pane", desk: DESK, item: STRIP, plane: "a" },
			{
				kind: "strip",
				desk: DESK,
				item: STRIP,
				drop: { plane: "b", edge: "right" },
			},
		);
		expect(currentRoutes()).toEqual(["b", "a"]);
		shipDesks(AT, { [DESK]: row("a", "b", "c") });
		expect(currentRoutes()).toEqual(["a", "b", "c"]);
	});

	it("hands set_roles to the router, and / lands on home with the desks", async () => {
		ensureLanding();
		expect(currentRoute()).toEqual({ kind: "pending" });
		shipDesks(AT, {});
		applyDesksWrite(AT, { op: "set_roles", roles: { home: "p_home", settings: "p_set" } });
		expect(currentRoles()).toEqual({ home: "p_home", settings: "p_set", search: "" });
		await Promise.resolve();
		expect(window.location.pathname).toBe("/c/@p_home");
	});

	it("ignores any other write", () => {
		applyDesksWrite(AT, { op: "noise" });
		applyDesksWrite(AT, null);
		expect(knownDesks()).toBeNull();
		expect(currentRoles()).toBeNull();
	});
});

describe("desks by id", () => {
	it("takes a desk and its place in any order, and lets a dropped desk go", () => {
		applyDesksWrite(AT, { op: "desks.clear" });
		applyDesksWrite(AT, { op: "desks.insert", ids: ["desk0002", DESK], after: "" });
		// A place with no desk yet is skipped until the desk lands.
		applyDesksWrite(AT, { op: "set_desk", desk_id: DESK, desk: row("a") });
		expect(deskOrder()).toEqual([DESK]);
		applyDesksWrite(AT, { op: "set_desk", desk_id: "desk0002", desk: row("b") });
		expect(deskOrder()).toEqual(["desk0002", DESK]);
		applyDesksWrite(AT, { op: "desks.insert", ids: ["desk0002"], after: DESK });
		expect(deskOrder()).toEqual([DESK, "desk0002"]);
		applyDesksWrite(AT, { op: "drop_desk", desk_id: DESK });
		applyDesksWrite(AT, { op: "desks.remove", ids: [DESK] });
		expect(deskOrder()).toEqual(["desk0002"]);
		expect(Object.keys(knownDesks() ?? {})).toEqual(["desk0002"]);
	});
});

describe("moving a desk", () => {
	const three = () =>
		shipDesks(AT, { aaaa0001: row("a", "b"), bbbb0002: row("a", "b"), cccc0003: row("a", "b") });

	it("moves it in front of another, or last, here at once, and sends desk.move", () => {
		three();
		vi.mocked(notifyOp).mockClear();
		moveDesk("cccc0003", "aaaa0001");
		expect(deskOrder()).toEqual(["cccc0003", "aaaa0001", "bbbb0002"]);
		moveDesk("cccc0003", "");
		expect(deskOrder()).toEqual(["aaaa0001", "bbbb0002", "cccc0003"]);
		expect(sent().map((s) => [s.op, s.args])).toEqual([
			["desk.move", { desk_id: "cccc0003", before: "aaaa0001" }],
			["desk.move", { desk_id: "cccc0003", before: "" }],
		]);
	});

	it("sends nothing for a move that leaves the order as it is", () => {
		three();
		vi.mocked(notifyOp).mockClear();
		moveDesk("aaaa0001", "aaaa0001");
		moveDesk("aaaa0001", "bbbb0002");
		expect(sent()).toEqual([]);
	});

	it("takes the shipped order as the truth after its own move", () => {
		three();
		moveDesk("cccc0003", "aaaa0001");
		three();
		expect(deskOrder()).toEqual(["aaaa0001", "bbbb0002", "cccc0003"]);
	});
});

describe("items write", () => {
	const plane = (id: string, p: string) => ({
		id,
		kind: "plane" as const,
		original: { plane: p, params: {} },
	});
	const desk = (...items: ReturnType<typeof plane>[]): Desk => ({ name: "D", items });

	it("is null when nothing changed", () => {
		expect(itemsWrite(DESK, desk(plane("aaaaaa", "a")), desk(plane("aaaaaa", "a")))).toBeNull();
	});

	it("sets a changed or new item, without its id, and deletes one gone", () => {
		const was = desk(plane("aaaaaa", "a"), plane("bbbbbb", "b"));
		const now = desk(plane("aaaaaa", "x"), plane("cccccc", "c"));
		expect(itemsWrite(DESK, was, now)).toEqual({
			desk_id: DESK,
			sets: {
				aaaaaa: { kind: "plane", original: { plane: "x", params: {} } },
				cccccc: { kind: "plane", original: { plane: "c", params: {} } },
			},
			deletes: ["bbbbbb"],
			order: ["aaaaaa", "cccccc"],
		});
	});

	it("sends a reorder alone", () => {
		const was = desk(plane("aaaaaa", "a"), plane("bbbbbb", "b"));
		const now = desk(plane("bbbbbb", "b"), plane("aaaaaa", "a"));
		expect(itemsWrite(DESK, was, now)).toEqual({
			desk_id: DESK,
			sets: {},
			deletes: [],
			order: ["bbbbbb", "aaaaaa"],
		});
	});
});

describe("writes out", () => {
	it("writes only the items that changed, through the node's path, after the tick", async () => {
		shipDesks(AT, { [DESK]: row("a", "b") });
		dropOn(
			{ kind: "pane", desk: DESK, item: STRIP, plane: "a" },
			{
				kind: "strip",
				desk: DESK,
				item: STRIP,
				drop: { plane: "b", edge: "right" },
			},
		);
		expect(sent()).toEqual([]);
		await Promise.resolve();
		const strip = knownDesks()?.[DESK]?.items[0];
		const { id: _, ...value } = strip as NonNullable<typeof strip>;
		expect(sent()).toEqual([
			{
				path: AT,
				op: "items.write",
				args: {
					writes: [{ desk_id: DESK, sets: { [STRIP]: value }, deletes: [], order: [STRIP] }],
				},
			},
		]);
	});

	it("creates a desk the server does not have, then writes what changes until the echo", async () => {
		shipDesks(AT, {});
		const id = createDesk();
		expect(sent().map((s) => s.op)).toEqual(["desk.create"]);
		expect(sent()[0].args).toEqual({ desk_id: id, desk: { name: "Untitled", items: [] } });
		// Another tab's feed before the echo: the new desk stays.
		shipDesks(AT, {});
		expect(knownDesks()?.[id]).toEqual({ name: "Untitled", items: [] });
		renameDesk(id, "Mine");
		await Promise.resolve();
		expect(sent().map((s) => [s.op, s.args])).toEqual([
			["desk.create", { desk_id: id, desk: { name: "Untitled", items: [] } }],
			["desk.rename", { desk_id: id, name: "Mine" }],
		]);
		// The echo lands: from now on it is the store's.
		shipDesks(AT, { [id]: { name: "Mine", items: [] } });
		shipDesks(AT, {});
		expect(knownDesks()).toEqual({});
	});

	it("deletes a desk at once, and sends the delete", () => {
		shipDesks(AT, { [DESK]: row("a", "b") });
		deleteDesk(DESK);
		expect(knownDesks()).toEqual({});
		expect(sent()).toEqual([{ path: AT, op: "desk.delete", args: { desk_id: DESK } }]);
	});

	it("sends the delete for a desk the router closes, a tab on it going home", () => {
		roles();
		const two = { [DESK]: row("a", "b"), desk0002: row("x", "y") };
		shipDesks(AT, two);
		window.history.replaceState(null, "", `/d/desk0002/${STRIP}`);
		closeDesk("desk0002");
		expect(window.location.pathname).toBe("/c/@p_home");
		expect(knownDesks()).toEqual({ [DESK]: row("a", "b") });
		expect(sent()).toEqual([{ path: AT, op: "desk.delete", args: { desk_id: "desk0002" } }]);
	});

	it("sends a role", () => {
		applyDesksWrite(AT, { op: "set_roles", roles: { home: "a", settings: "b", search: "c" } });
		setRole("home", "p_new");
		expect(sent()).toEqual([
			{ path: AT, op: "role.set", args: { role: "home", plane_id: "p_new" } },
		]);
	});

	it("sends a move between desks as one items.write", async () => {
		const two = { [DESK]: row("a", "b"), desk0002: { name: "Other", items: [] } };
		shipDesks(AT, two);
		vi.mocked(notifyOp).mockClear();
		dropOn({ kind: "item", desk: DESK, item: STRIP }, { kind: "end", desk: "desk0002" });
		await Promise.resolve();
		expect(sent().map((s) => s.op)).toEqual(["items.write"]);
		const writes = (sent()[0].args as { writes: { desk_id: string }[] }).writes;
		expect(writes.map((w) => w.desk_id).sort()).toEqual([DESK, "desk0002"].sort());
	});

	it("sends nothing before the node has fed it", () => {
		setRole("home", "p_new");
		expect(sent()).toEqual([]);
	});
});
