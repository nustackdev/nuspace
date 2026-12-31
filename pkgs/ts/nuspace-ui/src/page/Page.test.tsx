// A Page in jsdom over the played server (../testing/space.ts): what the
// keyboard does to Blocks, the input line, the menu, and the prose rules.
//
// A prose Block draws a `Doc` here, a stand-in for softstone's markdown editor:
// it registers a handle whose text is a string, and a test says its intents.
// The editor itself is softstone's to test, and jsdom has no geometry for it.

import { History, NodeView, pathKey, register } from "@nustackdev/nu-ui";
import { registerMarkdown } from "@nustackdev/nu-ui/nodes";
import { Toaster, TooltipProvider } from "@softstone/ui";
import type { IntentListener, MarkdownHandle, MarkdownIntent } from "@softstone/ui/markdown";
import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useRuns } from "../core/runs";
import { ARRANGEMENT, type KindProps, MEMBERSHIP, PAGES, ROOT, type Row, VIEW } from "../core/wire";
import { block, type Cell, DOC, LIST, openSpace, page, type Space } from "../testing/space";
import "./PageRun";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};

// -- A markdown editor that is a string

/** The text of each prose Block, by id: what its Cell keeps. */
const texts = new Map<string, string>();
/** The caret of a mid-text split: what is after it. */
let after = "";
const focused = vi.fn();
const listeners = new Map<string, Set<IntentListener>>();

function docOf(id: string): MarkdownHandle {
	const text = () => texts.get(id) ?? "";
	const heard = new Set<IntentListener>();
	listeners.set(id, heard);
	return {
		focus: (at) => focused(id, at),
		blank: () => text() === "",
		markdown: text,
		tail: () => after,
		split: () => "",
		cut: () => {
			texts.set(id, text().slice(0, text().length - after.length));
			return { tail: after, keep: () => {}, undo: () => {} };
		},
		append: (md) => texts.set(id, text() + md),
		type: (s) => texts.set(id, text() + s),
		commit: () => {},
		hint: () => {},
		saved: (fn) => {
			fn();
			return () => {};
		},
		onIntent: (fn) => {
			heard.add(fn);
			return () => heard.delete(fn);
		},
	};
}

/** Which Block the Run at `path` is of. */
const blockAt = (path: readonly string[]) =>
	space.cells.find((c) => space.at(c.id)?.at(-1) === path[2])?.id ?? "";

register("Markdown", {
	component: ({ path }: { path: string[] }) => {
		// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
		useEffect(() => {
			const reg = registerMarkdown(path);
			reg.editable(docOf(blockAt(path)));
			return () => reg.leave();
		}, [pathKey(path)]);
		return <div />;
	},
});

// -- The Page on the screen

let space: Space;
let host: HTMLDivElement;
let root: Root;

function Stage() {
	const run = useRuns(PAGES).get("p");
	return run ? <NodeView path={[...PAGES, run]} /> : null;
}

const prose = (id: string, text = id) => {
	texts.set(id, text);
	return block(id, "p", {
		cls: ["block", "prose"],
		draws: { text: ["Markdown", { value: text, readonly: false }] },
	});
};

const open = (...blocks: ReturnType<typeof block>[]) => openKind({}, ...blocks);

/** A Page that is a document but for what `kind` says. */
function openKind(kind: KindProps, ...blocks: ReturnType<typeof block>[]) {
	openCells(page("p", ROOT, { kind: { ...DOC, ...kind } }), ...blocks);
}

function openCells(...cells: Cell[]) {
	space = openSpace({ cells, opens: ["p"] });
	act(() =>
		root.render(
			<TooltipProvider>
				<Stage />
				<Toaster />
			</TooltipProvider>,
		),
	);
}

const $ = <T extends HTMLElement = HTMLElement>(q: string) => document.querySelector<T>(q) as T;
const pageEl = () => $("[data-page]");
const row = (id: string) => $(`[data-block="${id}"]`);
const lines = () => [...host.querySelectorAll<HTMLInputElement>("input[aria-label='New block']")];
const endLine = () => lines().at(-1) as HTMLInputElement;
const menu = () => document.querySelector("[data-slot='popover-content']");
const selected = () =>
	[...host.querySelectorAll<HTMLElement>("[data-block]")]
		.filter((r) =>
			r.querySelector("[data-block-body]")?.className.split(" ").includes("bg-doc-hover"),
		)
		.map((r) => r.dataset.block);
const shown = () =>
	[...host.querySelectorAll<HTMLElement>("[data-block]")]
		.filter((r) => !r.hidden)
		.map((r) => r.dataset.block);
const blocks = () => space.cells.filter((c) => c.cls.includes("block")).map((c) => c.id);
const answer = () => act(() => space.answer());
const last = () => space.heard.at(-1);

const press = (el: Element, key: string, init: KeyboardEventInit = {}) =>
	act(() => {
		el.dispatchEvent(
			new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init }),
		);
	});
const type = (el: HTMLInputElement, value: string) =>
	act(() => {
		Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(el, value);
		el.dispatchEvent(new Event("input", { bubbles: true }));
	});
/** An intent from the editor of `id`. True when the Page acted. */
const say = (id: string, i: MarkdownIntent) => {
	let acted = false;
	act(() => {
		acted = [...(listeners.get(id) ?? [])].some((fn) => fn(i));
	});
	return acted;
};
const openMenu = (id: string) =>
	press(row(id).querySelector("[data-block-grip]") as Element, "Enter");
const plus = (id: string) =>
	act(() => row(id).querySelector<HTMLElement>("[data-block-add]")?.click());

beforeEach(() => {
	History.push("/");
	texts.clear();
	after = "";
	focused.mockClear();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	act(() => root.unmount());
	host.remove();
	space.close();
});

describe("a Block", () => {
	it("shows why it failed in place of what it drew, and runs again", () => {
		open(block("a", "p"), block("quiet", "p", { draws: {}, state: "ok" }));
		expect(row("a").textContent).toContain("a");
		expect(row("quiet").textContent).toContain("No view");
		act(() => space.run("a", "failed", "boom"));
		expect(row("a").querySelector("[role='alert']")?.textContent).toContain("boom");
		expect(row("a").querySelector("[data-block-ui]")).toBeNull();
	});

	it("draws in the order of the rows, whatever order the Runs came in", () => {
		open(block("a", "p"), block("b", "p"));
		act(() => space.run("a", "failed", "x"));
		plus("a");
		press(lines()[0], "/");
		press(lines()[0], "Enter");
		answer();
		expect(shown()).toEqual(["a", blocks().at(-1), "b"]);
	});
});

describe("the input line", () => {
	it("takes the caret on an empty Page, and typing makes a prose Block with all that was typed", () => {
		open();
		expect(document.activeElement).toBe(endLine());
		type(endLine(), "h");
		type(endLine(), "hi");
		expect(endLine().value).toBe("hi");
		expect(last()).toMatchObject({ event: "membership.add", spot: {} });
		answer();
		const [made] = blocks();
		expect(texts.get(made)).toBe("hi");
		expect(focused).toHaveBeenCalledWith(made, "end");
		expect(endLine().value).toBe("");
	});

	/** An empty Page beside another one, on a desk where the person is on `on`. */
	const beside = (on: string) => {
		const pane = (cell: string) => ({ share: 1, original: { cell, params: {} } });
		// The first pane has the focus until another one gets it.
		const columns = [on, on === "p" ? "q" : "p"].map((cell) => ({ panes: [pane(cell)] }));
		const items = [{ id: "strip", kind: "strip" as const, columns }];
		space = openSpace({
			cells: [page("p"), page("q")],
			opens: ["p", "q"],
			desks: { desk: { name: "Desk", items } },
		});
		History.push("/d/desk/strip");
		act(() =>
			root.render(
				<TooltipProvider>
					<Stage />
				</TooltipProvider>,
			),
		);
	};

	it("leaves the caret where it is on a Page beside the one you are on", () => {
		beside("q");
		expect(document.activeElement).toBe(document.body);
	});

	it("takes it on the one you are on", () => {
		beside("p");
		expect(document.activeElement).toBe(endLine());
	});

	/** Something on the screen as the Page opens. */
	const with_ = (el: HTMLElement, state?: string) => {
		if (state) {
			el.setAttribute("role", "dialog");
			el.dataset.state = state;
		}
		document.body.append(el);
		return el;
	};

	it("leaves the caret in a field, and with a dialog that is open", () => {
		const field = with_(document.createElement("input"));
		field.focus();
		open();
		expect(document.activeElement).toBe(field);
		field.remove();
		act(() => root.unmount());
		space.close();
		root = createRoot(host);
		const dialog = with_(document.createElement("div"), "open");
		open();
		expect(document.activeElement).toBe(document.body);
		dialog.remove();
	});

	it("takes it from a field in a dialog that closes", () => {
		const dialog = with_(document.createElement("div"), "closed");
		const field = document.createElement("input");
		dialog.append(field);
		field.focus();
		open();
		expect(document.activeElement).toBe(endLine());
		dialog.remove();
	});

	it("gets its text back when the Block can't be added", () => {
		open();
		type(endLine(), "hi");
		Object.assign(space.heard[0], { recipe: "nuspace.none" });
		answer();
		expect(endLine().value).toBe("hi");
		expect(blocks()).toEqual([]);
	});

	it("opens with `+`, and goes with Escape", () => {
		open(block("a", "p"), block("b", "p"));
		plus("a");
		expect(lines()).toHaveLength(2);
		expect(document.activeElement).toBe(lines()[0]);
		press(lines()[0], "Escape");
		expect(lines()).toHaveLength(1);
		expect(selected()).toEqual(["a"]);
	});
});

describe("the menu", () => {
	it("filters, picks, and puts the Block where the line was", () => {
		open(block("a", "p"), block("b", "p"));
		plus("a");
		press(lines()[0], "/");
		expect(menu()?.textContent).toContain("Prose");
		type(lines()[0], "nothing like it");
		expect(menu()?.textContent).toContain("Nothing matches");
		type(lines()[0], "pro");
		press(lines()[0], "Enter");
		expect(last()).toMatchObject({ recipe: "nuspace.markdown", spot: { after: "a" } });
		answer();
		expect(shown()).toHaveLength(3);
		expect(focused).toHaveBeenCalledWith(blocks().at(-1), "end");
	});

	it("stands in for a blank Block, which a pick replaces and Escape brings back", () => {
		open(prose("a", ""), block("b", "p"));
		expect(say("a", { kind: "slash" })).toBe(true);
		expect(shown()).toEqual(["b"]);
		press(lines()[0], "Escape");
		expect(shown()).toEqual(["a", "b"]);
		expect(focused).toHaveBeenLastCalledWith("a", "start");

		say("a", { kind: "slash" });
		press(lines()[0], "Enter");
		answer();
		answer();
		expect(blocks()).toHaveLength(2);
		expect(blocks()).not.toContain("a");
		expect(shown()).toEqual([blocks().at(-1), "b"]);
	});

	it("has the caret in the line, and goes with Escape or by deleting past its start", () => {
		open(block("a", "p"));
		act(() => endLine().focus());
		press(endLine(), "/");
		expect(endLine().getAttribute("role")).toBe("combobox");
		const lit = document.getElementById(endLine().getAttribute("aria-activedescendant") ?? "");
		expect(lit?.textContent).toBe("Prose");
		type(endLine(), "pr");
		press(endLine(), "Backspace");
		expect(menu()).not.toBeNull();
		press(endLine(), "Escape");
		expect(menu()).toBeNull();
		expect(document.activeElement).toBe(endLine());
		expect(endLine().hasAttribute("role")).toBe(false);

		// It starts anew, with nothing of what was typed.
		press(endLine(), "/");
		expect(endLine().value).toBe("");
		press(endLine(), "Backspace");
		expect(menu()).toBeNull();
	});

	it("leaves the keys of an input method alone", () => {
		open(block("a", "p"));
		press(endLine(), "/");
		press(endLine(), "Enter", { isComposing: true });
		expect(menu()).not.toBeNull();
		expect(last()?.event).not.toBe("membership.add");
	});

	it("adds what is clicked, and a press in it keeps the caret in the line", () => {
		open(block("a", "p"));
		act(() => endLine().focus());
		press(endLine(), "/");
		const row = menu()?.querySelector<HTMLElement>("[role='option']");
		const down = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
		act(() => void row?.dispatchEvent(down));
		expect(down.defaultPrevented).toBe(true);
		act(() => row?.click());
		expect(last()).toMatchObject({ recipe: "nuspace.markdown", spot: { after: "a" } });
		expect(menu()).toBeNull();
	});
});

describe("selected Blocks", () => {
	it("walk, extend and shrink with the arrows, and go with Backspace", () => {
		open(block("a", "p"), block("b", "p"), block("c", "p"));
		press(endLine(), "ArrowUp");
		// The end line belongs to writing: next to a Block that isn't prose it stays.
		expect(selected()).toEqual([]);
		press(endLine(), "Escape");
		expect(selected()).toEqual(["c"]);
		press(pageEl(), "ArrowUp");
		press(pageEl(), "ArrowDown", { shiftKey: true });
		expect(selected()).toEqual(["b", "c"]);
		press(pageEl(), "ArrowUp", { shiftKey: true });
		expect(selected()).toEqual(["b"]);
		press(pageEl(), "ArrowDown", { shiftKey: true });
		press(pageEl(), "Backspace");
		expect(last()).toMatchObject({ event: "membership.remove", blocks: ["b", "c"] });
		// Gone from sight before the Page answers.
		expect(shown()).toEqual(["a"]);
		expect(selected()).toEqual(["a"]);
		answer();
		expect(blocks()).toEqual(["a"]);
	});

	it("let go of a Block another window removes", () => {
		open(block("a", "p"), block("b", "p"));
		press(endLine(), "Escape");
		act(() => space.detach("b"));
		press(pageEl(), "Backspace");
		expect(space.heard).toEqual([]);
	});
});

describe("Blocks side by side", () => {
	/** a, then b over c beside d, then e. */
	const rows: Row[] = [
		{ kind: "block", block: "a" },
		{
			kind: "strip",
			columns: [
				{ blocks: ["b", "c"], share: 0.4 },
				{ blocks: ["d"], share: 0.6 },
			],
		},
		{ kind: "block", block: "e" },
	];
	const side = (of = rows) =>
		openCells(page("p", ROOT, { kind: DOC, rows: of }), ...[..."abcde"].map((id) => prose(id)));
	const columns = () =>
		[...host.querySelectorAll("[data-layout-column]")].map((c) =>
			[...c.querySelectorAll<HTMLElement>("[data-block]")].map((r) => r.dataset.block),
		);

	it("are walked column by column, by the caret and by the arrows", () => {
		side();
		expect(columns()).toEqual([["b", "c"], ["d"]]);
		say("c", { kind: "leave", dir: "down", extend: false, x: 7 });
		expect(focused).toHaveBeenLastCalledWith("d", { x: 7, edge: "first" });
		say("d", { kind: "leave", dir: "up", extend: false, x: 7 });
		expect(focused).toHaveBeenLastCalledWith("c", { x: 7, edge: "last" });
		say("c", { kind: "leave", dir: "down", extend: true, x: 7 });
		expect(selected()).toEqual(["c", "d"]);
		press(pageEl(), "ArrowDown", { shiftKey: true });
		expect(selected()).toEqual(["c", "d", "e"]);
	});

	it("get a new one in their column, and a line above only where there is a place for it", () => {
		side();
		plus("b");
		expect(lines()[0].closest("[data-layout-column]")).not.toBeNull();
		type(lines()[0], "x");
		answer();
		expect(columns()).toEqual([["b", expect.stringContaining("new-"), "c"], ["d"]]);
		const offers = (id: string) => {
			press(row(id).querySelector("[data-block-grip]") as Element, "Enter");
			const all = [...document.querySelectorAll("[role='menuitem']")].map((i) => i.textContent);
			press(document.querySelector("[role='menu']") as Element, "Escape");
			return all.includes("Insert above");
		};
		expect(["a", "b", "c", "d", "e"].map(offers)).toEqual([true, false, true, false, false]);
	});

	it("keep their editors as others in the strip go", () => {
		side();
		const [d, c] = [row("d"), row("c")];
		texts.set("b", "");
		say("b", { kind: "erase", dir: "back" });
		answer();
		expect(columns()).toEqual([["c"], ["d"]]);
		act(() => space.detach("c"));
		expect(columns()).toEqual([["d"]]);
		expect(row("d")).toBe(d);
		expect(c.isConnected).toBe(false);
		// It has the row to itself now.
		expect(d.getAttribute("data-layout-row")).toBe("d");
	});

	it("join the one above in their column, and split into it", () => {
		side();
		say("c", { kind: "erase", dir: "back" });
		expect(texts.get("b")).toBe("bc");
		answer();
		expect(columns()).toEqual([["b"], ["d"]]);
		after = "c";
		say("b", { kind: "break", at: "mid" });
		answer();
		answer();
		expect(columns()[0]).toHaveLength(2);
		expect(texts.get("b")).toBe("b");
	});

	it("move as one row with the arrows and Cmd, and not over an end", () => {
		side();
		say("b", { kind: "leave", dir: "down", extend: true, x: 0 });
		press(pageEl(), "ArrowUp", { metaKey: true });
		expect(last()).toMatchObject({
			event: "arrangement.place",
			blocks: ["b", "c"],
			spot: { rows: [rows[1], rows[0], rows[2]] },
		});
		answer();
		expect(selected()).toEqual(["b", "c"]);
		const heard = space.heard.length;
		press(pageEl(), "ArrowUp", { ctrlKey: true });
		expect(space.heard).toHaveLength(heard);
	});

	it("are wider and narrower with the handle between them, or as another window says", () => {
		side();
		const shares = () =>
			[...host.querySelectorAll<HTMLElement>("[data-layout-column]")].map((c) =>
				Number.parseFloat(c.style.flex),
			);
		expect(shares()).toEqual([40, 60]);
		press($("[data-slot='resizable-handle']"), "ArrowRight");
		const [b, d] = [0.45, 0.55].map((n) => expect.closeTo(n));
		expect(last()).toMatchObject({
			event: "arrangement.place",
			blocks: [],
			spot: { rows: [rows[0], { columns: [{ share: b }, { share: d }] }, rows[2]] },
		});
		answer();
		const heard = space.heard.length;
		const other = [
			{ blocks: ["b", "c"], share: 0.1 },
			{ blocks: ["d"], share: 0.9 },
		];
		act(() => space.arrange("p", [rows[0], { kind: "strip", columns: other }, rows[2]]));
		// Never narrower than a column can be dragged to, and that isn't sent.
		expect(shares()[0]).toBeGreaterThan(10);
		expect(space.heard).toHaveLength(heard);
	});
});

describe("prose", () => {
	it("crosses into the prose next to it, and stops at another kind", () => {
		open(prose("a"), prose("b"), block("c", "p"));
		expect(say("b", { kind: "leave", dir: "up", extend: false, x: 7 })).toBe(true);
		expect(focused).toHaveBeenLastCalledWith("a", { x: 7, edge: "last" });
		focused.mockClear();
		expect(say("b", { kind: "leave", dir: "down", extend: false, x: 7 })).toBe(true);
		expect(focused).not.toHaveBeenCalled();
		expect(say("b", { kind: "leave", dir: "down", extend: true, x: 7 })).toBe(true);
		expect(selected()).toEqual(["b", "c"]);
	});

	it("goes when it is blank, the caret above, below or in the end line", () => {
		open(prose("a", ""), prose("b", ""), prose("c", ""));
		say("b", { kind: "erase", dir: "back" });
		expect(focused).toHaveBeenLastCalledWith("a", "end");
		answer();
		say("a", { kind: "erase", dir: "back" });
		expect(focused).toHaveBeenLastCalledWith("c", "start");
		answer();
		say("c", { kind: "erase", dir: "back" });
		expect(document.activeElement).toBe(endLine());
		answer();
		expect(blocks()).toEqual([]);
	});

	it("joins the one above, and splits in two at the caret", () => {
		open(prose("a", "one"), prose("b", " two"));
		say("b", { kind: "erase", dir: "back" });
		expect(texts.get("a")).toBe("one two");
		answer();
		expect(blocks()).toEqual(["a"]);

		after = " two";
		say("a", { kind: "break", at: "mid" });
		// Until the new Block holds it, the text stays where it is.
		expect(texts.get("a")).toBe("one two");
		answer();
		const made = blocks()[1];
		expect([texts.get("a"), texts.get(made)]).toEqual(["one", " two"]);
		expect(focused).toHaveBeenLastCalledWith(made, "start");
	});

	it("opens a line below with Cmd+Enter at the end", () => {
		open(prose("a"), prose("b"));
		say("a", { kind: "break", at: "end" });
		expect(document.activeElement).toBe(lines()[0]);
		expect(lines()).toHaveLength(2);
		press(lines()[0], "Escape");
		expect(focused).toHaveBeenLastCalledWith("a", "kept");
	});
});

describe("a list", () => {
	const openList = (...ids: string[]) =>
		openCells(page("p", ROOT, { kind: LIST }), ...ids.map((id) => block(id, "p")));

	it("draws the blocks in the order of the space, one to a row", () => {
		openList("a", "b", "c");
		expect(shown()).toEqual(["a", "b", "c"]);
		act(() => space.add(block("d", "p")));
		expect(shown()).toEqual(["a", "b", "c", "d"]);
		act(() => space.detach("b"));
		expect(shown()).toEqual(["a", "c", "d"]);
	});

	it("shows empty, with the caret in its line", () => {
		openList();
		expect(document.activeElement).toBe(endLine());
		type(endLine(), "hi");
		expect(last()).toMatchObject({ event: "membership.add", spot: {} });
		answer();
		expect(texts.get(shown()[0] as string)).toBe("hi");
	});

	it("adds between two and on top, and moves some by key as one place", () => {
		openList("a", "b", "c");
		plus("a");
		press(lines()[0], "/");
		press(lines()[0], "Enter");
		expect(last()).toMatchObject({ event: "membership.add", spot: { after: "a" } });
		answer();
		expect(shown()).toEqual(["a", expect.stringContaining("new"), "b", "c"]);

		press(endLine(), "Escape");
		press(pageEl(), "ArrowUp", { shiftKey: true });
		expect(selected()).toEqual(["b", "c"]);
		press(pageEl(), "ArrowUp", { metaKey: true });
		expect(last()).toMatchObject({
			event: "arrangement.place",
			blocks: ["b", "c"],
			spot: { after: "a" },
		});
		answer();
		press(pageEl(), "ArrowUp", { metaKey: true });
		expect(last()).toMatchObject({ blocks: ["b", "c"], spot: { before: "a" } });
		answer();
		expect(shown().slice(0, 3)).toEqual(["b", "c", "a"]);
		expect(selected()).toEqual(["b", "c"]);
		const heard = space.heard.length;
		press(pageEl(), "ArrowUp", { metaKey: true });
		expect(space.heard).toHaveLength(heard);
	});
});

describe("an Undo", () => {
	it("puts a block of a list where it was, also after others were removed and moved", async () => {
		openCells(page("p", ROOT, { kind: LIST }), ...["a", "b", "c", "d"].map((id) => block(id, "p")));
		const remove = (id: string) => {
			openMenu(id);
			const item = [...document.querySelectorAll<HTMLElement>("[role='menuitem']")].at(-1);
			return act(async () => {
				item?.click();
				await new Promise((done) => setTimeout(done));
				space.answer();
			});
		};
		const undo = () => {
			const button = [...document.querySelectorAll("button")].find((b) => b.textContent === "Undo");
			act(() => button?.click());
			answer();
		};
		await remove("b");
		undo();
		expect(shown()).toEqual(["a", "b", "c", "d"]);
		// Another window takes one out, and then another one is removed here.
		act(() => space.detach("a"));
		await remove("c");
		undo();
		expect(last()).toMatchObject({ event: "membership.restore", spot: { after: "b" } });
		expect(shown()).toEqual(["b", "c", "d"]);
	});
});

describe("what is refused", () => {
	it("is told in a toast", () => {
		open(block("a", "p"));
		act(() => space.refuse("p", "cell b is not in the space"));
		expect(document.body.textContent).toContain("Could not do it");
		expect(document.body.textContent).toContain("cell b is not in the space");
	});
});

describe("moving a Block to another Page", () => {
	const dialog = () => document.querySelector<HTMLElement>("[role='dialog']");
	const offered = () => [...document.querySelectorAll("[cmdk-item]")].map((i) => i.textContent);
	const pick = () => {
		press(row("a").querySelector("[data-block-grip]") as Element, "Enter");
		const item = [...document.querySelectorAll<HTMLElement>("[role='menuitem']")].find((i) =>
			i.textContent?.includes("Move to page"),
		);
		return click(item);
	};
	/** What a menu does with a pick, it does once it is gone. */
	const click = (el?: HTMLElement) =>
		act(async () => {
			el?.click();
			await new Promise((done) => setTimeout(done));
		});

	it("lists the others, some at a time, and sends the one that is picked", async () => {
		const others = Array.from({ length: 7 }, (_, nr) => page(`other-${nr}`));
		openCells(page("p"), ...others, block("a", "p"));
		await pick();
		expect(dialog()?.querySelector("[aria-label='Loading pages']")).not.toBeNull();
		answer();
		// Its own is not among them.
		expect(offered()).toEqual([
			...[0, 1, 2, 3, 4].map((nr) => `other-${nr}/c/other-${nr}`),
			"More pages",
		]);
		await click(document.querySelectorAll<HTMLElement>("[cmdk-item]")[5]);
		answer();
		expect(offered()).toHaveLength(7);
		const field = document.querySelector<HTMLInputElement>("[cmdk-input]") as HTMLInputElement;
		type(field, "r-3");
		expect(offered()).toEqual(["other-3/c/other-3"]);
		expect(dialog()?.querySelector("mark")?.textContent).toBe("r-3");
		type(field, "");
		await click(document.querySelectorAll<HTMLElement>("[cmdk-item]")[5]);
		expect(last()).toMatchObject({ event: "cell.move", cell: "a", into: "other-5", before: "" });
		answer();
		expect(shown()).toEqual([]);
		expect(dialog()).toBeNull();
	});

	it("says when there is no other, and leaves the block selected", async () => {
		open(block("a", "p"));
		await pick();
		answer();
		expect(dialog()?.textContent).toContain("No other page to move to");
		press(document.activeElement as Element, "Escape");
		expect(selected()).toEqual(["a"]);
		expect(last()).toMatchObject({ event: "pages.list" });
	});
});

describe("the kind of a Page", () => {
	const NO_ADD = { [MEMBERSHIP.addEnabled]: undefined };
	const NO_REMOVE = { [MEMBERSHIP.removeEnabled]: undefined };
	const items = () =>
		[...document.querySelectorAll("[role='menuitem']")].map((i) => i.textContent?.trim());
	const column = () => pageEl().firstElementChild as HTMLElement;

	it("offers nothing to add with where nothing is added", () => {
		openKind(NO_ADD, prose("a"), prose("b", ""));
		expect(lines()).toEqual([]);
		expect(host.querySelector("[data-block-add]")).toBeNull();
		for (const at of ["end", "mid"] as const) expect(say("a", { kind: "break", at })).toBe(false);
		expect(say("b", { kind: "slash" })).toBe(false);
		// Down from the last Block there is nowhere to go.
		expect(say("b", { kind: "leave", dir: "down", extend: false, x: 0 })).toBe(false);
		openMenu("a");
		expect(items()).toEqual(["aCopy ID", "Restart", "Move to page…", "Delete"]);
		const tail = $("[data-page-tail]");
		expect(tail.className).not.toContain("cursor-text");
		act(() => tail.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })));
		expect(space.heard).toEqual([]);
	});

	it("offers nothing to remove with where nothing is removed", () => {
		openKind(NO_REMOVE, prose("a"), prose("b", ""));
		expect(say("b", { kind: "erase", dir: "back" })).toBe(false);
		expect(say("b", { kind: "slash" })).toBe(false);
		press(endLine(), "Escape");
		expect(selected()).toEqual(["b"]);
		for (const key of ["Backspace", "Delete"]) press(pageEl(), key);
		expect(shown()).toEqual(["a", "b"]);
		openMenu("a");
		expect(items()).toEqual(["aCopy ID", "Insert above", "Insert below", "Restart"]);
		expect(space.heard).toEqual([]);
	});

	it("draws a bare Block alone, which is still selected and removed by key", () => {
		openKind({ [VIEW.frame]: "bare" }, block("a", "p"), block("b", "p"));
		expect(host.querySelector("[data-block-gutter]")).toBeNull();
		expect(shown()).toEqual(["a", "b"]);
		press(endLine(), "Escape");
		expect(selected()).toEqual(["b"]);
		press(pageEl(), "Backspace");
		expect(last()).toMatchObject({ event: "membership.remove", blocks: ["b"] });
	});

	it("moves nothing with the arrangement off, and adds only at the end", () => {
		const columns = [
			{ blocks: ["b"], share: 0.5 },
			{ blocks: ["c"], share: 0.5 },
		];
		const rows: Row[] = [
			{ kind: "block", block: "a" },
			{ kind: "strip", columns },
		];
		const off = { ...DOC, [ARRANGEMENT.enabled]: false };
		openCells(page("p", ROOT, { kind: off, rows }), ...["a", "b", "c"].map((id) => prose(id)));
		expect(lines()).toHaveLength(1);
		expect(host.querySelector("[data-block-add]")).toBeNull();
		expect($("[data-slot='resizable-handle']")).toBeNull();
		for (const at of ["end", "mid"] as const) expect(say("a", { kind: "break", at })).toBe(false);
		openMenu("a");
		expect(items()).toEqual(["aCopy ID", "Restart", "Move to page…", "Delete"]);
		press(document.activeElement as Element, "Escape");
		for (const key of ["ArrowDown", "ArrowUp"]) press(pageEl(), key, { metaKey: true });
		expect(space.heard).toEqual([]);
		type(endLine(), "h");
		expect(last()).toMatchObject({ event: "membership.add", spot: { after: "c" } });
	});

	it("follows what is turned on and off while it is open", () => {
		openKind(
			{ ...NO_ADD, [ARRANGEMENT.enabled]: false, [MEMBERSHIP.removeEnabled]: false },
			block("a", "p"),
		);
		expect(lines()).toEqual([]);
		const say = (said: KindProps) => act(() => space.says("p", said));
		say({ [MEMBERSHIP.addEnabled]: true });
		expect(lines()).toHaveLength(1);
		expect(host.querySelector("[data-block-add]")).toBeNull();
		say({ [ARRANGEMENT.enabled]: true, [MEMBERSHIP.removeEnabled]: true });
		plus("a");
		expect(lines().length).toBeGreaterThan(0);
		openMenu("a");
		expect(items()).toEqual([
			"aCopy ID",
			"Insert above",
			"Insert below",
			"Restart",
			"Move to page…",
			"Delete",
		]);
		press(document.activeElement as Element, "Escape");
		say({ [MEMBERSHIP.addEnabled]: false, [VIEW.width]: "full", [VIEW.frame]: "bare" });
		expect(lines()).toEqual([]);
		expect(host.querySelector("[data-block-gutter]")).toBeNull();
	});

	it("is as wide as it says, with space under it or none", () => {
		openKind({ [VIEW.width]: "board", [VIEW.gutter]: false }, block("a", "p"));
		expect(column().className).toContain("--page-cap:var(--page-board)");
		expect($("[data-page-tail]")).toBeNull();
	});

	it("is a document where it says nothing", () => {
		openKind({ [VIEW.width]: undefined, [VIEW.gutter]: undefined }, block("a", "p"));
		expect(column().className).toContain("--page-cap:var(--doc-grid-width)");
		expect($("[data-page-tail]").className).toContain("cursor-text");
		expect(host.querySelector("[data-block-gutter]")).not.toBeNull();
	});
});
