// The desks of a window: a change shows at once, and what comes back of it
// later never undoes a newer one, against the played server.

import { History } from "@nustackdev/ui-kit";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import * as M from "../desk/model";
import { openSpace, type Space } from "../testing/space";
import { changeDesk, deleteDesk, itemsWrite, knownDesks, moveDesk, writeDesks } from "./desks";
import { currentRoute, focusPane, openDesk, openPane, resetRouter, showPath } from "./router";
import type { Desk, Item, Link } from "./wire";

const L = (cell: string): Link => ({ cell, params: {} });
const one = (id: string, cell = id): Item => ({ id, kind: "cell", original: L(cell) });
const desk = (name: string, ...items: Item[]): Desk => ({ name, items });
const pair = M.makeStrip(desk("", one("s", "x")), "s", { original: L("y") }, "right").items[0];

let space: Space;
const names = () => Object.values(knownDesks() ?? {}).map((d) => d.name);
const events = () => space.heard.map((ev) => ev.event);
const url = () => History.current().url;

beforeEach(() => {
	window.history.replaceState(null, "", "/");
	resetRouter();
	space = openSpace({ desks: { a: desk("A", one("1"), pair), b: desk("B") } });
});
afterEach(() => space.close());

it("is not known before the server says it, and not once its session is gone", () => {
	expect(names()).toEqual(["A", "B"]);
	space.close();
	expect(knownDesks()).toBeNull();
	space = openSpace({ booting: true });
	History.push("/d/a");
	expect(currentRoute()).toEqual({ kind: "pending" });
});

it("says what changed on some desks at once, new ones first", () => {
	const was = knownDesks() as Record<string, Desk>;
	const taken = M.takeItem(was.a, "1") as { item: Item; desk: Desk };
	writeDesks({ a: taken.desk, b: M.putItem(was.b, taken.item, 0), c: desk("C") });
	expect(space.heard).toMatchObject([
		{ event: "desk.create", desk: "c", name: "C", items: [] },
		{
			event: "items.write",
			writes: [
				{ desk: "a", sets: {}, deletes: ["1"], order: ["s"] },
				{ desk: "b", sets: { 1: { kind: "cell", original: L("1") } }, deletes: [], order: ["1"] },
			],
		},
	]);
	const now = knownDesks();
	space.answer();
	expect(knownDesks()).toEqual(now);
	expect(itemsWrite("a", was.a, was.a)).toBeNull();
});

it("keeps what this window did last over the answers to what it did before", () => {
	const seen: string[][] = [];
	changeDesk("a", (d) => M.rename(d, "A1"));
	changeDesk("a", (d) => M.rename(d, "A2"));
	moveDesk("a", "");
	// One by one, as they come.
	for (const name of ["A1", "A2"]) {
		space.desk({ ...knownDesks(), a: { ...(knownDesks() as Record<string, Desk>).a, name } });
		seen.push(names());
	}
	expect(seen.flat()).not.toContain("A1");
	// Another window is no answer to anything.
	space.desk({ a: desk("Theirs"), b: desk("B") });
	expect(names()).toContain("Theirs");
	deleteDesk("b");
	expect(events().at(-1)).toBe("desk.delete");
	expect(names()).toEqual(["Theirs"]);
	// Refused: the server says how it is.
	space.desk({ a: desk("Theirs"), b: desk("B") });
	expect(names()).toEqual(["Theirs", "B"]);
});

describe("the stage", () => {
	it("is at the first item of a desk, and has a focus of its own for each strip", () => {
		openDesk("a");
		expect(url()).toBe("/d/a/1");
		openPane("a", "s", "y");
		expect(currentRoute()).toMatchObject({ kind: "item", desk: "a", focus: "y" });
		focusPane("a", "s", "gone");
		expect(currentRoute()).toMatchObject({ focus: "x" });
		openDesk("b");
		expect(currentRoute()).toEqual({ kind: "desk", desk: "b" });
		History.push("/d/a/nope");
		expect(currentRoute()).toEqual({ kind: "missing", address: "/d/a/nope" });
	});

	it("goes on to what is left when what it shows is gone, here or in another window", () => {
		History.push("/c/@m");
		showPath("m", ["m"]);
		openDesk("a");
		changeDesk("a", (d) => M.closeItem(d, "1"));
		expect(url()).toBe("/d/a");
		expect(currentRoute()).toMatchObject({ kind: "item", item: { id: "s" } });
		space.desk({ b: desk("B") });
		expect(url()).toBe("/");
		expect(currentRoute()).toMatchObject({ kind: "solo", cell: "m" });
	});
});
