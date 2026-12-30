// A Page in jsdom over the played server (../testing/space.ts): what the
// keyboard does to Blocks, the input line, the menu, and the prose rules.
//
// A prose Block draws a `Doc` here, a stand-in for the kit's markdown editor:
// it registers a handle whose text is a string, and a test says its intents.
// The editor itself is the kit's to test, and jsdom has no geometry for it.

import {
	type IntentListener,
	type MarkdownHandle,
	type MarkdownIntent,
	NodeView,
	pathKey,
	register,
	registerMarkdown,
	TooltipProvider,
} from "@nustackdev/ui-kit";
import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useRuns } from "../core/runs";
import { type KindProps, MEMBERSHIP, PAGES, ROOT, VIEW } from "../core/wire";
import { block, DOC, openSpace, page, type Space } from "../testing/space";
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
	space = openSpace({
		cells: [page("p", ROOT, { kind: { ...DOC, ...kind } }), ...blocks],
		opens: ["p"],
	});
	act(() =>
		root.render(
			<TooltipProvider>
				<Stage />
			</TooltipProvider>,
		),
	);
}

const $ = <T extends HTMLElement = HTMLElement>(q: string) => document.querySelector<T>(q) as T;
const pageEl = () => $("[data-page]");
const row = (id: string) => $(`[data-block="${id}"]`);
const lines = () => [...host.querySelectorAll<HTMLInputElement>("input[aria-label='New block']")];
const endLine = () => lines().at(-1) as HTMLInputElement;
const menu = () => document.querySelector("[role='listbox']");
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
const plus = (id: string) =>
	act(() => row(id).querySelector<HTMLElement>("[data-block-add]")?.click());

beforeEach(() => {
	window.history.replaceState(null, "", "/");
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
		expect(shown()).toEqual(["a", blocks()[1], "b"]);
	});
});

describe("the input line", () => {
	it("takes the caret on an empty Page, and typing makes a prose Block with all that was typed", () => {
		open();
		expect(document.activeElement).toBe(endLine());
		type(endLine(), "h");
		type(endLine(), "hi");
		expect(endLine().value).toBe("hi");
		expect(last()).toMatchObject({ event: "membership.add", after: null });
		answer();
		const [made] = blocks();
		expect(texts.get(made)).toBe("hi");
		expect(focused).toHaveBeenCalledWith(made, "end");
		expect(endLine().value).toBe("");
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
		expect(last()).toMatchObject({ recipe: "nuspace.markdown", after: "a" });
		answer();
		expect(shown()).toHaveLength(3);
		expect(focused).toHaveBeenCalledWith(blocks()[1], "end");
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
		expect(shown()).toEqual(blocks());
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

describe("the kind of a Page", () => {
	const NO_ADD = { [MEMBERSHIP.addEnabled]: undefined };
	const NO_REMOVE = { [MEMBERSHIP.removeEnabled]: undefined };
	const items = () =>
		[...document.querySelectorAll("[role='menuitem']")].map((i) => i.textContent?.trim());
	const openMenu = (id: string) =>
		press(row(id).querySelector("[data-block-grip]") as Element, "Enter");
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
		expect(items()).toEqual(["aCopy ID", "Restart", "Delete"]);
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

	it("is as wide as it says, with space under it or none", () => {
		openKind({ [VIEW.width]: "board", [VIEW.gutter]: false }, block("a", "p"));
		expect(column().className).toContain("max-w-doc-board");
		expect($("[data-page-tail]")).toBeNull();
	});

	it("is a document where it says nothing", () => {
		openKind({ [VIEW.width]: undefined, [VIEW.gutter]: undefined }, block("a", "p"));
		expect(column().className).toContain("max-w-doc-page");
		expect($("[data-page-tail]").className).toContain("cursor-text");
		expect(host.querySelector("[data-block-gutter]")).not.toBeNull();
	});
});
