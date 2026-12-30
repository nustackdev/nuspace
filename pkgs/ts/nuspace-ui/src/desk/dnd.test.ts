// The table of what a drop does to the desks (pure), and what it does in a
// window: what goes out, where the window goes, and what stays.

import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { knownDesks } from "../core/desks";
import { currentRoute, focusedCell, resetRouter } from "../core/router";
import type { CellItem, Desk, Item, Link, Pane, Strip } from "../core/wire";
import type { Payload } from "../drag/payload";
import { openSpace, page, type Space } from "../testing/space";
import { closeTrayWindow, getTrays, openTrayWindow } from "../tray/store";
import {
	ALREADY_IN_DESK,
	canDrop,
	canDropOnSolo,
	dropDoes,
	dropInFull,
	dropInNewDesk,
	dropInTray,
	dropOn,
	dropOnSolo,
	dropSays,
	idleInFull,
	idleInTray,
	NO_HOME_IN_TRAY,
	NO_NESTING,
	NO_STRIP_IN_FULL,
	NO_STRIP_IN_TRAY,
	onScreen,
	planDrop,
	refusal,
	type Target,
	whyNot,
	whyNotInFull,
	whyNotInTray,
	whyNotOnSolo,
} from "./dnd";
import type { Drop } from "./model";
import { shown } from "./model";

const DESK = "desk0001";
const OTHER = "desk0002";

const L = (cell: string, params: Record<string, string> = {}): Link => ({ cell, params });

function pi(id: string, cell: string, recent?: Link): CellItem {
	return recent
		? { id, kind: "cell", original: L(cell), recent }
		: { id, kind: "cell", original: L(cell) };
}

function pn(cell: string, recent?: Link): Pane {
	return recent ? { share: 1, original: L(cell), recent } : { share: 1, original: L(cell) };
}

function st(id: string, ...panes: Pane[]): Strip {
	return { id, kind: "strip", columns: panes.map((p) => ({ panes: [p] })) };
}

function dk(...items: Item[]): Desk {
	return { name: "D", items };
}

function sketch(desk: Desk | undefined): unknown[] {
	return (desk?.items ?? []).map((i) =>
		i.kind === "cell"
			? `${i.id}:${shown(i).cell}`
			: { [i.id]: i.columns.map((c) => c.panes.map((p) => shown(p).cell)) },
	);
}

/** Desk: Cell alones `a` (navigated to `x`) and `d`, a strip of `b` and `c`. Other: Cell alone `o`, a strip of `p` and `q`. */
function world(): Record<string, Desk> {
	return {
		[DESK]: dk(
			pi("aaaaaa", "a", L("x")),
			st("ssssss", pn("b"), pn("c", L("e"))),
			pi("dddddd", "d"),
		),
		[OTHER]: dk(pi("oooooo", "o"), st("tttttt", pn("p"), pn("q"))),
	};
}

/** A random source that steps, so minting is the same every run. */
function steps(): () => number {
	let n = 0;
	return () => {
		n = (n + 0.37) % 1;
		return n;
	};
}

const plan = (payload: Parameters<typeof planDrop>[1], target: Parameters<typeof planDrop>[2]) =>
	planDrop(world(), payload, target, steps());

let space: Space | null = null;
/** A window at `address`, on these desks. */
function openAt(address: string, desks = world()) {
	window.history.replaceState(null, "", address);
	resetRouter();
	space = openSpace({ cells: [page("home")], desks });
}
afterEach(() => {
	space?.close();
	space = null;
	for (const cell of getTrays().order) closeTrayWindow(cell);
});

const writes = () => (space?.heard ?? []).filter((ev) => ev.event === "items.write");
const made = () => Object.entries(knownDesks() ?? {}).filter(([id]) => id !== DESK && id !== OTHER);
const deskOf = (id: string) => sketch(knownDesks()?.[id]);
const link = (cell: string, params = {}) => ({ kind: "link", link: L(cell, params) }) as const;

describe("the drag table", () => {
	it("a tree row onto a desk title: a new Cell alone at the end", () => {
		const out = plan({ kind: "link", link: L("n") }, { kind: "end", desk: DESK });
		expect(out?.[DESK].items[3]).toMatchObject({ kind: "cell", original: L("n") });
		expect(out?.[DESK].items).toHaveLength(4);
		expect(Object.keys(out ?? {})).toEqual([DESK]);
	});

	it("a tree row between items: a new Cell alone there", () => {
		const out = plan({ kind: "link", link: L("n") }, { kind: "between", desk: DESK, index: 1 });
		expect(out?.[DESK].items[1]).toMatchObject({ kind: "cell", original: L("n") });
	});

	it("a tree row onto a Cell alone: a strip in its place, same id", () => {
		const out = plan(
			{ kind: "link", link: L("n") },
			{ kind: "onto", desk: DESK, item: "dddddd", edge: "right" },
		);
		expect(sketch(out?.[DESK])[2]).toEqual({ dddddd: [["d"], ["n"]] });
	});

	it("a tree row inside a strip: a pane there, new column or stacked", () => {
		const between = plan(
			{ kind: "link", link: L("n") },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 1 } },
		);
		expect(sketch(between?.[DESK])[1]).toEqual({ ssssss: [["b"], ["n"], ["e"]] });
		const stacked = plan(
			{ kind: "link", link: L("n") },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { cell: "e", edge: "bottom" } },
		);
		expect(sketch(stacked?.[DESK])[1]).toEqual({ ssssss: [["b"], ["e", "n"]] });
		const column = plan(
			{ kind: "link", link: L("n") },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { column: 0 } },
		);
		expect(sketch(column?.[DESK])[1]).toEqual({ ssssss: [["b", "n"], ["e"]] });
	});

	it("a cell the strip shows already: nothing", () => {
		expect(
			plan(
				{ kind: "link", link: L("b") },
				{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 0 } },
			),
		).toBeNull();
	});

	it("Cell alone row onto a Cell alone: a strip, the dragged one gone, its recent kept", () => {
		const out = plan(
			{ kind: "item", desk: DESK, item: "aaaaaa" },
			{ kind: "onto", desk: DESK, item: "dddddd", edge: "left" },
		);
		expect(sketch(out?.[DESK])).toEqual([{ ssssss: [["b"], ["e"]] }, { dddddd: [["x"], ["d"]] }]);
		expect((out?.[DESK].items[1] as Strip | undefined)?.columns[0].panes[0]).toMatchObject({
			original: L("a"),
			recent: L("x"),
		});
	});

	it("Cell alone row inside a strip: a pane there", () => {
		const out = plan(
			{ kind: "item", desk: DESK, item: "dddddd" },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 2 } },
		);
		expect(sketch(out?.[DESK])).toEqual(["aaaaaa:x", { ssssss: [["b"], ["e"], ["d"]] }]);
	});

	it("an item between items, same desk: moved there", () => {
		const out = plan(
			{ kind: "item", desk: DESK, item: "aaaaaa" },
			{ kind: "between", desk: DESK, index: 3 },
		);
		expect(sketch(out?.[DESK])).toEqual([{ ssssss: [["b"], ["e"]] }, "dddddd:d", "aaaaaa:x"]);
		expect(
			plan({ kind: "item", desk: DESK, item: "aaaaaa" }, { kind: "between", desk: DESK, index: 1 }),
		).toBeNull();
	});

	it("an item between items, another desk: moved there with its links, both desks written", () => {
		const out = plan(
			{ kind: "item", desk: DESK, item: "ssssss" },
			{ kind: "between", desk: OTHER, index: 1 },
		);
		expect(sketch(out?.[OTHER])).toEqual([
			"oooooo:o",
			{ ssssss: [["b"], ["e"]] },
			{ tttttt: [["p"], ["q"]] },
		]);
		expect(sketch(out?.[DESK])).toEqual(["aaaaaa:x", "dddddd:d"]);
		const end = plan({ kind: "item", desk: DESK, item: "aaaaaa" }, { kind: "end", desk: OTHER });
		expect(end?.[OTHER].items[2]).toEqual(pi("aaaaaa", "a", L("x")));
	});

	it("a strip lands only between items", () => {
		expect(
			plan(
				{ kind: "item", desk: DESK, item: "ssssss" },
				{ kind: "onto", desk: DESK, item: "dddddd", edge: "left" },
			),
		).toBeNull();
		expect(
			plan(
				{ kind: "item", desk: OTHER, item: "tttttt" },
				{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 0 } },
			),
		).toBeNull();
	});

	it("an item onto itself: nothing", () => {
		expect(
			plan(
				{ kind: "item", desk: DESK, item: "dddddd" },
				{ kind: "onto", desk: DESK, item: "dddddd", edge: "left" },
			),
		).toBeNull();
	});

	it("a pane row between items: out of its strip as a Cell alone, the strip of one a Cell alone", () => {
		const out = plan(
			{ kind: "pane", desk: DESK, item: "ssssss", cell: "e" },
			{ kind: "between", desk: DESK, index: 0 },
		);
		const desk = out?.[DESK] as Desk;
		expect(sketch(desk).slice(1)).toEqual(["aaaaaa:x", "ssssss:b", "dddddd:d"]);
		expect(desk.items[0]).toMatchObject({ kind: "cell", original: L("c"), recent: L("e") });
	});

	it("a pane row into another desk: a Cell alone there, its strip left as a Cell alone", () => {
		const out = plan(
			{ kind: "pane", desk: DESK, item: "ssssss", cell: "b" },
			{ kind: "end", desk: OTHER },
		);
		expect(sketch(out?.[OTHER]).slice(0, 2)).toEqual(["oooooo:o", { tttttt: [["p"], ["q"]] }]);
		expect(out?.[OTHER].items[2]).toMatchObject({ kind: "cell", original: L("b") });
		expect(out?.[DESK].items[1]).toEqual(pi("ssssss", "c", L("e")));
	});

	it("a pane onto a Cell alone: a strip, the pane keeping its links", () => {
		const out = plan(
			{ kind: "pane", desk: DESK, item: "ssssss", cell: "e" },
			{ kind: "onto", desk: DESK, item: "dddddd", edge: "right" },
		);
		expect(sketch(out?.[DESK])).toEqual(["aaaaaa:x", "ssssss:b", { dddddd: [["d"], ["e"]] }]);
	});

	it("a pane inside its own strip: moved", () => {
		const out = plan(
			{ kind: "pane", desk: DESK, item: "ssssss", cell: "b" },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 2 } },
		);
		expect(sketch(out?.[DESK])[1]).toEqual({ ssssss: [["e"], ["b"]] });
		expect(
			plan(
				{ kind: "pane", desk: DESK, item: "ssssss", cell: "b" },
				{ kind: "strip", desk: DESK, item: "ssssss", drop: { at: 0 } },
			),
		).toBeNull();
	});

	it("a pane inside another desk's strip: a pane there, both desks written", () => {
		const out = plan(
			{ kind: "pane", desk: OTHER, item: "tttttt", cell: "q" },
			{ kind: "strip", desk: DESK, item: "ssssss", drop: { cell: "b", edge: "top" } },
		);
		expect(sketch(out?.[DESK])[1]).toEqual({ ssssss: [["q", "b"], ["e"]] });
		expect(sketch(out?.[OTHER])).toEqual(["oooooo:o", "tttttt:p"]);
	});

	it("unknown desks, items or panes: nothing", () => {
		expect(plan({ kind: "link", link: L("n") }, { kind: "end", desk: "zzzzzzzz" })).toBeNull();
		expect(
			plan({ kind: "item", desk: DESK, item: "zzzzzz" }, { kind: "end", desk: OTHER }),
		).toBeNull();
		expect(
			plan({ kind: "pane", desk: DESK, item: "ssssss", cell: "zz" }, { kind: "end", desk: OTHER }),
		).toBeNull();
	});
});

describe("what a drop says", () => {
	const cell = { kind: "link" as const, link: L("x") };
	const between: Target = { kind: "between", desk: DESK, index: 0 };

	it("pins a cell not on screen, moves an item, a pane or a cell on screen", () => {
		expect(dropDoes(cell, between).label).toBe("Pin");
		expect(dropDoes({ kind: "pane", desk: DESK, item: "s", cell: "x" }, between).label).toBe(
			"Move here",
		);
		expect(
			dropDoes({ kind: "item", desk: DESK, item: "a" }, { kind: "end", desk: DESK }).label,
		).toBe("Move here");
		expect(dropDoes({ ...cell, from: "full" }, between).label).toBe("Move here");
	});

	it("names a strip made or added to by where it lands", () => {
		const onto = (edge: "left" | "top") => ({ kind: "onto" as const, desk: DESK, item: "a", edge });
		const strip = (drop: Drop): Target => ({ kind: "strip", desk: DESK, item: "s", drop });
		expect(dropDoes(cell, onto("left")).label).toBe("Open to the side");
		expect(dropDoes(cell, onto("top")).label).toBe("Place above");
		expect(dropDoes(cell, strip({ cell: "y", edge: "right" })).label).toBe("New column");
		expect(dropDoes(cell, strip({ cell: "y", edge: "bottom" })).label).toBe("Place below");
		expect(dropDoes(cell, strip({ at: 0 })).label).toBe("New column");
		expect(dropDoes(cell, strip({ column: 0 })).label).toBe("Add to column");
	});
});

describe("why a drop is refused", () => {
	// a Cell alone of x, a strip of x and y, a Cell alone of y.
	const desks = { [DESK]: dk(pi("a", "x"), st("s", pn("x"), pn("y")), pi("b", "y")) };

	it("a cell a strip shows already: the desk holds it once", () => {
		const into: Target = { kind: "strip", desk: DESK, item: "s", drop: { at: 0 } };
		expect(refusal(desks, link("x"), into)).toBe(ALREADY_IN_DESK);
		expect(refusal(desks, { kind: "item", desk: DESK, item: "b" }, into)).toBe(ALREADY_IN_DESK);
		expect(refusal(desks, link("z"), into)).toBeNull();
	});

	it("a cell onto a Cell alone showing it", () => {
		const onto: Target = { kind: "onto", desk: DESK, item: "a", edge: "right" };
		expect(refusal(desks, link("x"), onto)).toBe(ALREADY_IN_DESK);
		expect(refusal(desks, { kind: "pane", desk: DESK, item: "s", cell: "x" }, onto)).toBe(
			ALREADY_IN_DESK,
		);
	});

	it("a cell another item of the desk shows, anywhere in it", () => {
		const one = { [DESK]: dk(pi("a", "x"), pi("b", "y")) };
		expect(refusal(one, link("x"), { kind: "between", desk: DESK, index: 2 })).toBe(
			ALREADY_IN_DESK,
		);
		expect(refusal(one, link("x"), { kind: "onto", desk: DESK, item: "b", edge: "left" })).toBe(
			ALREADY_IN_DESK,
		);
		expect(planDrop(one, link("x"), { kind: "end", desk: DESK })).toBeNull();
		expect(planDrop(one, link("z"), { kind: "end", desk: DESK })).not.toBeNull();
	});

	it("a whole strip anywhere but between items", () => {
		const strip = { kind: "item" as const, desk: DESK, item: "s" };
		expect(refusal(desks, strip, { kind: "onto", desk: DESK, item: "a", edge: "left" })).toBe(
			NO_NESTING,
		);
		expect(refusal(desks, strip, { kind: "between", desk: DESK, index: 3 })).toBeNull();
	});

	it("a drop that changes nothing says nothing", () => {
		const self = { kind: "item" as const, desk: DESK, item: "a" };
		expect(refusal(desks, self, { kind: "onto", desk: DESK, item: "a", edge: "left" })).toBeNull();
		const pane = { kind: "pane" as const, desk: DESK, item: "s", cell: "x" };
		const own: Target = {
			kind: "strip",
			desk: DESK,
			item: "s",
			drop: { cell: "x", edge: "left" },
		};
		expect(refusal(desks, pane, own)).toBeNull();
	});
});

describe("a drop in a window", () => {
	beforeEach(() => openAt(`/d/${DESK}/ssssss`));

	it("is one write for all the desks it touches, and none when it changes nothing", () => {
		dropOn({ kind: "item", desk: DESK, item: "aaaaaa" }, { kind: "end", desk: OTHER });
		expect(deskOf(OTHER)[2]).toBe("aaaaaa:x");
		expect(writes()).toHaveLength(1);
		dropOn(link("b"), { kind: "strip", desk: DESK, item: "ssssss", drop: { at: 0 } });
		expect(writes()).toHaveLength(1);
	});

	it("is offered only where the table writes something", () => {
		const strip = (drop: Drop): Target => ({ kind: "strip", desk: DESK, item: "ssssss", drop });
		const pane = { kind: "pane", desk: DESK, item: "ssssss", cell: "b" } as const;
		expect(canDrop(pane, strip({ cell: "b", edge: "left" }))).toBe(false);
		expect(canDrop(pane, strip({ cell: "e", edge: "top" }))).toBe(true);
		const item = { kind: "item", desk: DESK, item: "dddddd" } as const;
		expect(canDrop(item, { kind: "onto", desk: DESK, item: "dddddd", edge: "left" })).toBe(false);
		expect(canDrop(item, { kind: "onto", desk: DESK, item: "aaaaaa", edge: "left" })).toBe(true);
		expect(canDrop(null, strip({ at: 0 }))).toBe(true);
	});

	it("gives the pane it makes the focus", () => {
		expect(focusedCell()).toBe("b");
		dropOn(link("n"), { kind: "strip", desk: DESK, item: "ssssss", drop: { at: 2 } });
		expect(focusedCell()).toBe("n");
	});

	it("takes a cell that the desk shows as its item or pane, whatever dragged it", () => {
		const pane = { kind: "pane", desk: DESK, item: "ssssss", cell: "b" };
		expect(onScreen(link("b"))).toEqual(pane);
		expect(onScreen(link("x"))).toEqual({ kind: "item", desk: DESK, item: "aaaaaa" });
		expect(onScreen(link("z"))).toEqual(link("z"));
		dropOn(link("b"), { kind: "end", desk: OTHER });
		expect(deskOf(DESK)).toEqual(["aaaaaa:x", "ssssss:e", "dddddd:d"]);
		expect(deskOf(OTHER).at(-1)).toMatch(/:b$/);
	});

	it("opens a row of another desk on the one that shows, and that other one keeps it", () => {
		dropOn({ kind: "item", desk: OTHER, item: "oooooo" }, { kind: "end", desk: DESK });
		expect(deskOf(DESK).at(-1)).toMatch(/:o$/);
		expect(deskOf(OTHER)).toEqual(sketch(world()[OTHER]));
	});

	it("refuses a row of another desk whose cell shows already", () => {
		space?.close();
		openAt(`/d/${DESK}/ssssss`, { ...world(), [OTHER]: dk(pi("bbbbbb", "b")) });
		const row = { kind: "item", desk: OTHER, item: "bbbbbb" } as const;
		expect(canDrop(row, { kind: "end", desk: DESK })).toBe(false);
		expect(whyNot(row, { kind: "end", desk: DESK })).toBe(ALREADY_IN_DESK);
	});

	it("shows by itself what is dropped in the middle, and the desk keeps it", () => {
		dropInFull({ kind: "pane", desk: DESK, item: "ssssss", cell: "b" });
		expect(currentRoute()).toMatchObject({ kind: "solo", cell: "b" });
		expect(deskOf(DESK)).toEqual(sketch(world()[DESK]));
	});

	it("makes a new desk of a copy, or of a whole strip, which moves there", () => {
		dropInNewDesk({ kind: "pane", desk: DESK, item: "ssssss", cell: "b" });
		const [[id, desk]] = made();
		expect(sketch(desk)).toEqual([`${desk.items[0].id}:b`]);
		expect(currentRoute()).toMatchObject({ desk: id });
		expect(deskOf(DESK)).toEqual(sketch(world()[DESK]));
		dropInNewDesk({ kind: "item", desk: DESK, item: "ssssss" });
		expect(deskOf(DESK)).toEqual(["aaaaaa:x", "dddddd:d"]);
	});
});

describe("a drop beside a cell that shows by itself", () => {
	beforeEach(() => openAt("/c/@solo?k=v"));

	it("makes a desk of the two and goes there, the new one with the focus", () => {
		dropOnSolo(link("n"), L("solo", { k: "v" }), "right");
		const [[id, desk]] = made();
		expect(desk.name).toBe("Untitled");
		expect(sketch(desk)).toEqual([{ [desk.items[0].id]: [["solo"], ["n"]] }]);
		expect((desk.items[0] as Strip).columns[0].panes[0].original).toEqual(L("solo", { k: "v" }));
		expect(window.location.pathname).toBe(`/d/${id}/${desk.items[0].id}`);
		expect(focusedCell()).toBe("n");
	});

	it("leaves the desk that a pane comes from as it is", () => {
		dropOnSolo({ kind: "pane", desk: DESK, item: "ssssss", cell: "b" }, L("solo"), "left");
		const [[, desk]] = made();
		expect(sketch(desk)).toEqual([{ [desk.items[0].id]: [["b"], ["solo"]] }]);
		expect(deskOf(DESK)).toEqual(sketch(world()[DESK]));
	});

	it("takes nothing that can't sit beside it: itself, or a whole strip", () => {
		const whole = { kind: "item", desk: DESK, item: "ssssss" } as const;
		expect(canDropOnSolo(link("solo"), "solo")).toBe(false);
		expect(whyNotOnSolo(link("solo"))).toBeNull();
		expect(canDropOnSolo(whole, "solo")).toBe(false);
		expect(whyNotOnSolo(whole)).toBe(NO_NESTING);
		expect(canDropOnSolo({ kind: "item", desk: DESK, item: "aaaaaa" }, "solo")).toBe(true);
		expect(canDropOnSolo(null, "solo")).toBe(true);
		dropOnSolo(whole, L("solo"), "right");
		expect(made()).toEqual([]);
	});

	it("goes along when it is moved to a desk, with its params", () => {
		expect(onScreen(link("solo"))).toEqual({ ...link("solo", { k: "v" }), from: "full" });
		dropOn(link("solo"), { kind: "end", desk: OTHER });
		expect(currentRoute()).toMatchObject({ kind: "item", desk: OTHER, focus: "solo" });
		expect(knownDesks()?.[OTHER].items[2]).toMatchObject({ original: L("solo", { k: "v" }) });
	});

	it("moves a row between two desks that don't show", () => {
		dropOn({ kind: "item", desk: OTHER, item: "oooooo" }, { kind: "end", desk: DESK });
		expect(deskOf(DESK).at(-1)).toMatch(/:o$/);
		expect(deskOf(OTHER)).not.toContain("oooooo:o");
	});
});

describe("a drop on the tray", () => {
	const pane = { kind: "pane", desk: DESK, item: "ssssss", cell: "b" } as const;
	const tray = () => getTrays().order;

	it("opens a cell of its own, and it leaves the desk that shows, however it is dragged", () => {
		openAt(`/d/${DESK}/ssssss`);
		dropInTray(link("n", { k: "v" }), null);
		dropInTray(pane, null);
		dropInTray({ kind: "item", desk: DESK, item: "aaaaaa" }, null);
		dropInTray(link("d"), null);
		expect(tray()).toEqual(["n", "b", "x", "d"]);
		expect(getTrays().params.n).toEqual({ k: "v" });
		expect(deskOf(DESK)).toEqual(["ssssss:e"]);
	});

	it("opens a row of another desk, which keeps it", () => {
		openAt(`/d/${DESK}/ssssss`);
		dropInTray({ kind: "item", desk: OTHER, item: "oooooo" }, null);
		expect(tray()).toEqual(["o"]);
		expect(deskOf(OTHER)).toEqual(sketch(world()[OTHER]));
	});

	it("puts it in place of what a window shows, away from where it was", () => {
		openAt(`/d/${DESK}/ssssss`);
		for (const cell of ["n", "m"]) openTrayWindow(L(cell));
		dropInTray(pane, "n");
		expect(tray()).toEqual(["b", "m"]);
		expect(deskOf(DESK)[1]).toBe("ssssss:e");
		dropInTray(link("m"), "b");
		expect(tray()).toEqual(["m"]);
	});

	it("takes what shows by itself, and the stage goes home", () => {
		openAt("/c/@solo?k=v");
		dropInTray(link("solo"), null);
		expect(tray()).toEqual(["solo"]);
		expect(getTrays().params.solo).toEqual({ k: "v" });
		expect(window.location.pathname).toBe("/");
	});

	it("says why it takes no strip, nor home, and offers nothing that changes nothing", () => {
		openAt("/c/@home");
		expect(whyNotInTray(link("home"))).toBe(NO_HOME_IN_TRAY);
		const strip = { kind: "item", desk: DESK, item: "ssssss" } as const;
		expect(whyNotInTray(strip)).toBe(NO_STRIP_IN_TRAY);
		expect(whyNotInTray(link("n"))).toBeNull();
		expect(whyNotInTray(null)).toBeNull();
		openTrayWindow(L("n"));
		openTrayWindow(L("m"));
		expect([null, "n", "m"].map((on) => idleInTray(link("n"), on))).toEqual([true, true, false]);
		expect(idleInTray(null, null)).toBe(false);
	});
});

describe("a drop of what is in the tray", () => {
	beforeEach(() => {
		openAt(`/d/${DESK}/ssssss`);
		openTrayWindow(L("n", { k: "v" }));
	});
	const left = () => getTrays().order;
	const placed = () => ({ original: L("n", { k: "v" }) });

	it("moves it to a desk, at its end, beside a cell and in a strip, with its params", () => {
		expect(onScreen(link("n"))).toEqual({ ...link("n", { k: "v" }), from: "tray" });
		dropOn(link("n"), { kind: "strip", desk: DESK, item: "ssssss", drop: { at: 0 } });
		expect(knownDesks()?.[DESK].items[1]).toMatchObject({
			columns: [{ panes: [placed()] }, {}, {}],
		});
		expect(focusedCell()).toBe("n");
		expect(left()).toEqual([]);
		openTrayWindow(L("m"));
		dropOn(link("m"), { kind: "onto", desk: DESK, item: "dddddd", edge: "left" });
		expect(deskOf(DESK)[2]).toEqual({ dddddd: [["m"], ["d"]] });
		expect(left()).toEqual([]);
	});

	it("moves it to a desk that doesn't show, and the window stays where it is", () => {
		dropOn(link("n"), { kind: "end", desk: OTHER });
		expect(knownDesks()?.[OTHER].items.at(-1)).toMatchObject(placed());
		expect(left()).toEqual([]);
		expect(window.location.pathname).toBe(`/d/${DESK}/ssssss`);
	});

	it("shows it by itself, beside one that does, and on a new desk", () => {
		dropInFull(link("n"));
		expect(currentRoute()).toEqual({ kind: "solo", cell: "n", params: { k: "v" } });
		openTrayWindow(L("m", { a: "1" }));
		expect(canDropOnSolo(link("m"), "n")).toBe(true);
		dropOnSolo(link("m"), L("n"), "top");
		const [[, desk]] = made();
		expect(desk.items[0]).toMatchObject({
			columns: [{ panes: [{ original: L("m", { a: "1" }) }, { original: L("n") }] }],
		});
		openTrayWindow(L("o2", { b: "2" }));
		dropInNewDesk(link("o2"));
		expect(currentRoute()).toMatchObject({ kind: "item", focus: "o2" });
		expect(made()[1][1].items[0]).toMatchObject({ original: L("o2", { b: "2" }) });
	});
});

// Each kind of drag to each place, on a window that shows the strip of `b` and
// `e`: what it says, "-" where nothing is offered.
describe("from everywhere to everywhere", () => {
	const item = (desk: string, id: string) => ({ kind: "item", desk, item: id }) as const;
	const FROM = {
		"a row of the tree": link("n"),
		"that of a cell on the desk": link("d"),
		"the header of a pane": { kind: "pane", desk: DESK, item: "ssssss", cell: "b" },
		"a cell alone on the desk": item(DESK, "dddddd"),
		"a strip on the desk": item(DESK, "ssssss"),
		"a cell on another desk": item(OTHER, "oooooo"),
		"a strip on another desk": item(OTHER, "tttttt"),
		"a window of the tray": link("w"),
	} as const;
	const TO: Record<string, Target | "full" | "bar" | "window"> = {
		title: { kind: "end", desk: DESK },
		"another title": { kind: "end", desk: OTHER },
		"beside a cell": { kind: "onto", desk: DESK, item: "aaaaaa", edge: "left" },
		"beside a pane": {
			kind: "strip",
			desk: DESK,
			item: "ssssss",
			drop: { cell: "e", edge: "right" },
		},
		"above a pane": { kind: "strip", desk: DESK, item: "ssssss", drop: { cell: "e", edge: "top" } },
		middle: "full",
		bar: "bar",
		window: "window",
	};
	const said = (payload: Payload, to: (typeof TO)[string]): string => {
		if (to === "full") return whyNotInFull(payload) ?? (idleInFull(payload) ? "-" : "Open in full");
		if (typeof to === "string") {
			if (idleInTray(payload, to === "bar" ? null : "w")) return "-";
			return whyNotInTray(payload) ?? (to === "bar" ? "Open in tray" : "Replace");
		}
		return canDrop(payload, to) ? dropSays(payload, to).label : (whyNot(payload, to) ?? "-");
	};
	const NOT_FULL = NO_STRIP_IN_FULL;
	const TABLE: Record<keyof typeof FROM, string[]> = {
		"a row of the tree": [
			"Pin",
			"Pin",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"Open in tray",
			"Replace",
		],
		"that of a cell on the desk": [
			"-",
			"Move here",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"Open in tray",
			"Replace",
		],
		"the header of a pane": [
			"Move here",
			"Move here",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"Open in tray",
			"Replace",
		],
		"a cell alone on the desk": [
			"-",
			"Move here",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"Open in tray",
			"Replace",
		],
		"a strip on the desk": [
			"Move here",
			"Move here",
			NO_NESTING,
			NO_NESTING,
			NO_NESTING,
			NOT_FULL,
			NO_STRIP_IN_TRAY,
			NO_STRIP_IN_TRAY,
		],
		"a cell on another desk": [
			"Pin",
			"Move here",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"Open in tray",
			"Replace",
		],
		"a strip on another desk": [
			"Move here",
			"-",
			NO_NESTING,
			NO_NESTING,
			NO_NESTING,
			NOT_FULL,
			NO_STRIP_IN_TRAY,
			NO_STRIP_IN_TRAY,
		],
		"a window of the tray": [
			"Move here",
			"Move here",
			"Open to the side",
			"New column",
			"Place above",
			"Open in full",
			"-",
			"-",
		],
	};

	beforeEach(() => {
		openAt(`/d/${DESK}/ssssss`);
		openTrayWindow(L("w"));
	});
	it.each(Object.keys(FROM) as (keyof typeof FROM)[])("%s", (from) => {
		const all = Object.fromEntries(Object.keys(TO).map((to) => [to, said(FROM[from], TO[to])]));
		expect(all).toEqual(Object.fromEntries(Object.keys(TO).map((to, i) => [to, TABLE[from][i]])));
	});
});
