// The server side of the contract (../core/wire.ts), played in the browser
// for tests: the tab, and the Pages it runs.
//
// `openSpace` starts a window on the Cells it is given. It sends the frames
// the tab and a Page send, in their order, over the real tree store. What the
// browser tells it is kept in `heard`, and nothing is answered until the test
// says `answer()`, so what shows before the answer can be looked at too:
//
//   const space = openSpace({ cells: [page("growth"), block("goals", "growth")] });
//   act(() => root.render(<Shell />));
//   act(() => click(row));
//   act(() => space.answer());
//
// Everything that sends frames goes in `act`, once something is rendered.
// Moving the page is `History.push`, and a mounted `nav` (../App.tsx) reports
// it: `go` is for tests that mount none.

import { type ChainLevel, decode, encode, type Frame, OPS, type Path } from "@nustackdev/ui-core";
import { History, tree } from "@nustackdev/ui-kit";
import {
	BLOCK_ADDED,
	type BlockRunProps,
	CELLS,
	type CellProps,
	type Crumb,
	cellProp,
	inProp,
	type KindProps,
	type LastRun,
	type Look,
	MEMBERSHIP,
	MENU,
	NAV,
	PAGE_ADDED,
	PAGES,
	type PageRunProps,
	type Recipe,
	ROOT,
	ROWS,
	RUNS,
	RUNS_RAN,
	type RunState,
	SIDEBAR,
	SOLO,
	TYPES,
	VIEW,
	VIEWPORT,
} from "../core/wire";

/** A Cell, as the space keeps it. The order in the list is the order in its parent. */
export type Cell = {
	id: string;
	name: string;
	icon: string;
	/** The Cell it is in, `ROOT` for the top. */
	parent: string;
	cls: string[];
	/** The id of its Spec, "" for none. */
	spec: string;
	/** How its Run does once begun. One that listens, as any Page, stays `going`. */
	state: RunState;
	error: string;
	/** Its Run is there and has drawn nothing yet, until `run` says otherwise. */
	starting: boolean;
	/** What a Block draws: nodes of the kit, by name. */
	draws: Record<string, [type: string, props: Record<string, unknown>]>;
	/** What a Page says of its kind before its rows. */
	kind: KindProps;
};

type More = Partial<Omit<Cell, "id" | "parent">>;

/** The kind of Page nuspace brings, a document. */
export const DOC: KindProps = {
	[VIEW.width]: "doc",
	[VIEW.frame]: "full",
	[VIEW.gutter]: true,
	[MEMBERSHIP.addEnabled]: true,
	[MEMBERSHIP.removeEnabled]: true,
	[VIEWPORT.scrollEnabled]: true,
};

/** A Page named as its id, a document unless it says its `kind`. */
export function page(id: string, parent: string = ROOT, more: More = {}): Cell {
	return cell(id, parent, ["page", "mp-proc"], { spec: "nuspace.page", kind: DOC, ...more });
}

/** A Block named as its id, that draws its name. */
export function block(id: string, parent: string, more: More = {}): Cell {
	const draws: Cell["draws"] = { text: ["Text", { value: id }] };
	return cell(id, parent, ["block"], { spec: "nuspace.markdown", draws, ...more });
}

/** Any other Cell, named as its id: one without a Spec, unless it says one. */
export function plain(id: string, parent: string = ROOT, more: More = {}): Cell {
	return cell(id, parent, [], more);
}

function cell(id: string, parent: string, cls: string[], more: More): Cell {
	const run = { state: "going", error: "", starting: false } as const;
	return { id, name: id, icon: "", parent, cls, spec: "", ...run, draws: {}, kind: {}, ...more };
}

/** How many children a branch has at first, and more each time. Fewer than a real one. */
export const STEP = 5;

/** The Recipes nuspace brings. */
export const RECIPES: Recipe[] = [
	{
		id: "nuspace.page",
		title: "Empty",
		icon: "lucide:file-text",
		about: "An empty page. Add blocks with /, or nest pages under it.",
		menu: "page",
		writes: "",
	},
	{
		id: "nuspace.markdown",
		title: "Prose",
		icon: "lucide:type",
		about: "Text a person reads and edits, kept as markdown.",
		menu: "block",
		writes: "prose",
	},
];

/** An event the browser sent, and from where. */
export type Heard = { at: Path; event: string; [field: string]: unknown };

export type Space = {
	/** The Cells, live. Change them through the space, so the browser hears. */
	readonly cells: readonly Cell[];
	/** Every event so far, oldest first. */
	readonly heard: readonly Heard[];
	/** Do what the events not answered yet ask for. */
	answer: () => void;
	/** Open an address, as the tab does when the page moves there. */
	go: (uri: string) => void;
	/** Another window or an agent adds a Cell. */
	add: (cell: Cell) => void;
	/** A Cell is detached. */
	detach: (id: string) => void;
	/** A Cell gets another name or icon. */
	look: (id: string, look: { name?: string; icon?: string }) => void;
	/** A Cell gets another class. */
	classify: (id: string, cls: string[]) => void;
	/** Tell how the last Run of a Cell does. */
	ran: (id: string, run: Partial<LastRun>) => void;
	/** The Run of a Cell moves on: it failed, ended well, or goes on. */
	run: (id: string, state: RunState, error?: string) => void;
	/** Where the Run of an open Cell is on the tree, null for none. */
	at: (id: string) => Path | null;
	/** Close the window: no node, no watch, nobody who hears. */
	close: () => void;
};

export type SpaceOptions = {
	cells?: Cell[];
	recipes?: Recipe[];
	/** The Cells that are unfolded in the sidebar. */
	unfolded?: string[];
	/** Leave the window booting: the nodes are there and nothing is in them. */
	booting?: boolean;
};

/** Open a window on a space, at the address the page is on. */
export function openSpace(options: SpaceOptions = {}): Space {
	const { recipes = RECIPES, booting = false } = options;
	let cells = (options.cells ?? []).map((c) => ({ ...c }));
	let unfolded = [...(options.unfolded ?? [])];
	/** By Cell, how many of its children show, when not the first ones. */
	const limits = new Map<string, number>();
	/** The Page that is open and the Runs on it, by Cell. */
	let open: string | null = null;
	const runs = new Map<string, string>();
	let solo = "";
	const heard: Heard[] = [];
	let waiting: Heard[] = [];
	let count = 0;

	// -- Reading the Cells

	const find = (id: string) => cells.find((c) => c.id === id);
	const inside = (id: string, cls = "") =>
		cells.filter((c) => c.parent === id && (!cls || c.cls.includes(cls)));
	const isPage = (c?: Cell) => !!c?.spec && c.cls.includes("page");
	const above = (id: string): Cell[] => {
		const parent = find(find(id)?.parent ?? ROOT);
		return parent ? [...above(parent.id), parent] : [];
	};
	const lookOf = (c: Cell): Look => {
		const word = c.cls.find((w) => w !== "page") ?? (c.spec ? "cell" : "folder");
		const kind = isPage(c) ? "page" : c.cls.includes("block") ? "block" : word;
		return { name: c.name, icon: c.icon, kind, spec: c.spec };
	};
	const pathOf = (id: string) =>
		`/c/${[...above(id), find(id) as Cell].map((c) => encodeURIComponent(c.name)).join("/")}`;

	// -- Sending frames

	const frame = (f: Frame) => {
		// Through the codec, so only what fits on the wire arrives.
		tree.dispatch(decode(encode(f)));
	};
	const chainOf = (path: Path, type?: string, props = {}): ChainLevel[] =>
		path.map((segment, i) => {
			if (i === path.length - 1 && type) return [segment, type, props];
			if (path[0] !== PAGES[0]) return [segment, null, {}];
			return [segment, [TYPES.pages, TYPES.pageRun, TYPES.blockRun][i] ?? null, {}];
		});
	const init = (path: Path, type: string, props = {}) =>
		frame({ op: OPS.init, ref: path, payload: null, chain: chainOf(path, type, props) });
	const send = (path: Path, type: string, payload: unknown, op: string = OPS.write) =>
		frame({ op, ref: path, payload, chain: chainOf(path, type) });
	const erase = (path: Path) => frame({ op: OPS.remove, ref: path, payload: null });
	const watch = (path: Path, ...events: string[]) => {
		for (const event of events) frame({ op: OPS.watch, ref: path, payload: { event } });
	};
	const unwatch = (path: Path, ...events: string[]) => {
		for (const event of events) frame({ op: OPS.unwatch, ref: path, payload: { event } });
	};

	// -- A Page

	const PAGE_EVENTS = ["membership.add", "membership.remove", "block.restart"];

	const at = (id: string): Path | null => {
		const run = runs.get(id);
		if (!run || !open) return null;
		return id === open ? [...PAGES, run] : [...PAGES, runs.get(open) as string, run];
	};
	const begin = (id: string) => runs.set(id, `run-${++count}`);

	const drawRows = () => {
		const path = open && at(open);
		const c = open && find(open);
		if (!path || !open || !c || c.starting || c.state === "failed") return;
		const rows = inside(open, "block").map((b) => ({ kind: "block", block: b.id }));
		send(path, TYPES.pageRun, { [ROWS]: rows });
	};

	/** The node of a Block: who gives the place writes how it does, the Block draws in it. */
	const drawBlock = (id: string) => {
		const path = at(id);
		const c = find(id);
		if (!path || !c) return;
		const { state, error, cls } = c;
		if (state === "failed") erase(path);
		send(path, TYPES.blockRun, { cell: id, state, error, cls } satisfies BlockRunProps);
		if (state === "failed" || c.starting) return;
		for (const [name, [type, props]] of Object.entries(c.draws)) {
			const node = [...path, name];
			if (tree.getIn(node)) continue;
			init(node, type, props);
			watch(node, "change", "submit");
		}
	};

	const beginBlock = (id: string) => {
		const old = at(id);
		if (old) erase(old);
		begin(id);
		drawBlock(id);
	};

	const endBlock = (id: string) => {
		const path = at(id);
		runs.delete(id);
		if (path) erase(path);
	};

	const drawPage = () => {
		const path = open && at(open);
		const c = open && find(open);
		if (!path || !c) return;
		const trail: Crumb[] = above(c.id).map((p) => ({ id: p.id, ...lookOf(p) }));
		const { state, error } = c;
		const props: PageRunProps = { cell: c.id, state, error, ...lookOf(c), trail };
		send(path, TYPES.pageRun, props);
	};

	const beginPage = (id: string) => {
		runs.clear();
		open = id;
		begin(id);
		drawPage();
		const c = find(id);
		if (!c || c.starting || c.state === "failed") return;
		send(at(id) as Path, TYPES.pageRun, c.kind);
		watch(at(id) as Path, ...PAGE_EVENTS);
		drawRows();
		for (const b of inside(id, "block")) beginBlock(b.id);
	};

	const endPage = () => {
		const path = open && at(open);
		if (path) {
			unwatch(path, ...PAGE_EVENTS);
			erase(path);
		}
		open = null;
	};

	// -- The tab

	/** The whole tree: what is folded now goes out as null. */
	const drawSidebar = (folded: string[] = []) => {
		const props: Record<string, unknown> = {};
		for (const id of folded) props[inProp(id)] = null;
		for (const id of [ROOT, ...unfolded, ...(solo && solo !== open ? [solo] : [])]) {
			const limit = limits.get(id) ?? STEP;
			const listed = inside(id).slice(0, limit);
			props[inProp(id)] = { cells: listed.map((c) => c.id), more: inside(id).length > limit };
			for (const c of listed)
				props[cellProp(c.id)] = { ...lookOf(c), inside: inside(c.id).length > 0 };
		}
		send(CELLS, TYPES.cells, props);
		send(SIDEBAR, TYPES.sidebar, { unfolded });
	};

	/** The Cell on the stage, where it is shown as it is. */
	const drawCell = () => {
		const c = find(solo);
		if (!c || solo === open) return;
		const trail: Crumb[] = above(c.id).map((p) => ({ id: p.id, ...lookOf(p) }));
		const props: CellProps = {
			...lookOf(c),
			trail,
			cls: c.cls,
			version: c.spec && "1",
			attributes: [],
			args: "",
		};
		send([...CELLS, c.id], TYPES.cell, props);
	};

	const named = (path: string): string | null => {
		const parts = path.split("/").slice(2).map(decodeURIComponent);
		if (parts.length === 1 && parts[0].startsWith("@")) {
			const id = parts[0].slice(1);
			return find(id) ? id : null;
		}
		let id = ROOT;
		for (const name of parts) {
			const next = inside(id).find((c) => c.name === name);
			if (!next) return null;
			id = next.id;
		}
		return id === ROOT ? null : id;
	};

	const go = (uri: string) => {
		const [path, query] = uri.split("?");
		const home = path === "/";
		const id = home
			? find(solo)
				? solo
				: (inside(ROOT).find(isPage)?.id ?? "")
			: path.startsWith("/c/")
				? named(path)
				: null;
		if (id === null) {
			send(SOLO, TYPES.solo, { cell: "", missing: uri });
			return;
		}
		if (solo && solo !== open) erase([...CELLS, solo]);
		if (id && id !== solo) unfolded = [...new Set([...unfolded, ...above(id).map((p) => p.id)])];
		solo = id;
		if (id !== open) endPage();
		if (id !== open && isPage(find(id))) beginPage(id);
		drawSidebar();
		drawCell();
		send(SOLO, TYPES.solo, { cell: id, missing: "" });
		if (!id) return;
		const url = `${pathOf(id)}${query && !home ? `?${query}` : ""}`;
		if (url !== uri) send(NAV, "History", { action: "replace", uri: url });
	};

	// -- What the browser asks for

	/** The Cell a Recipe makes, with a name that is free in `parent`; an error for a Recipe there is none of. */
	const make = (recipe: string, parent: string): Cell | string => {
		const found = recipes.find((r) => r.id === recipe);
		if (!found) return `there is no Recipe ${recipe}`;
		const kind = found.id.split(".").at(-1) as string;
		const taken = cells.filter((c) => c.parent === parent).map((c) => c.name);
		let name = kind;
		for (let n = 2; taken.includes(name); n++) name = `${kind}-${n}`;
		const id = `new-${kind}-${++count}`;
		if (found.menu === "page") return page(id, parent, { name });
		return found.writes
			? block(id, parent, { name, cls: ["block", found.writes], draws: PROSE_DRAWS })
			: block(id, parent, { name });
	};

	/** What was typed in a Block is read back, as its program does, and there again when it is drawn anew. */
	const keep = ({ at: path, value }: Heard) => {
		const [, , run, name] = path;
		const c = cells.find((b) => runs.get(b.id) === run);
		const drawn = c?.draws[name];
		if (!c || !drawn) return;
		c.draws = { ...c.draws, [name]: [drawn[0], { ...drawn[1], value }] };
		frame({ op: OPS.read, ref: path, payload: null, id: `read-${++count}` });
	};

	const react = (ev: Heard) => {
		const text = (field: string) => String(ev[field] ?? "");
		switch (ev.event) {
			case "change":
			case "submit":
				if (ev.at[0] === NAV[0]) go(text("value"));
				else keep(ev);
				break;
			case "cell.more":
				limits.set(text("cell"), (limits.get(text("cell")) ?? STEP) + STEP);
				drawSidebar();
				break;
			case "cell.fold": {
				const id = text("cell");
				unfolded = unfolded.filter((u) => u !== id);
				if (ev.open) unfolded.push(id);
				drawSidebar(ev.open ? [] : [id]);
				break;
			}
			case "page.add": {
				const made = make(text("recipe"), text("parent"));
				const failed = typeof made === "string";
				if (!failed) {
					cells.push(made);
					drawSidebar();
				}
				const answer = { page: failed ? "" : made.id, error: failed ? made : "" };
				send(SIDEBAR, TYPES.sidebar, { token: ev.token, ...answer }, PAGE_ADDED);
				break;
			}
			case "page.restart": {
				const id = text("page");
				if (id !== open) break;
				endPage();
				Object.assign(find(id) as Cell, { state: "going", error: "" });
				beginPage(id);
				break;
			}
			case "membership.add": {
				const path = open && at(open);
				if (!path || !open) break;
				const made = make(text("recipe"), open);
				const failed = typeof made === "string";
				const answer = { block: failed ? "" : made.id, error: failed ? made : "" };
				send(path, TYPES.pageRun, { token: ev.token, ...answer }, BLOCK_ADDED);
				if (!failed) {
					const first = cells.findIndex((c) => c.parent === open && c.cls.includes("block"));
					const after = cells.findIndex((c) => c.id === ev.after);
					const top = first < 0 ? cells.length : first;
					cells.splice(ev.after === null ? top : after < 0 ? cells.length : after + 1, 0, made);
					drawRows();
					beginBlock(made.id);
				}
				break;
			}
			case "membership.remove":
				for (const id of ev.blocks as string[]) detach(id);
				break;
			case "block.restart":
				Object.assign(find(text("block")) as Cell, { state: "going", error: "" });
				beginBlock(text("block"));
				break;
		}
	};

	const hear = (ref: Path, payload: unknown) => {
		const ev = { ...(payload as Record<string, unknown>), at: ref } as Heard;
		heard.push(ev);
		waiting.push(ev);
	};

	// -- What others do to the space

	const detach = (id: string) => {
		const c = find(id);
		if (!c) return;
		cells = cells.filter((x) => x.id !== id);
		drawSidebar();
		if (c.parent !== open || !c.cls.includes("block")) return;
		drawRows();
		endBlock(id);
	};

	// -- Starting

	tree.setSender((f) => {
		const sent = decode(encode(f));
		if (sent.op === OPS.notify) hear(sent.ref, sent.payload);
		if (sent.op === OPS.batch)
			for (const [ref, payload] of sent.payload as [Path, unknown][]) hear(ref, payload);
	});
	erase([]);
	init(NAV, "History");
	init(MENU, TYPES.menu);
	init(SIDEBAR, TYPES.sidebar);
	init(SOLO, TYPES.solo);
	init(CELLS, TYPES.cells);
	init(RUNS, TYPES.runs);
	init(PAGES, TYPES.pages);
	watch(NAV, "change");
	watch(SIDEBAR, "cell.fold", "page.add");
	watch(CELLS, "cell.more");
	watch(PAGES, "page.restart");
	if (!booting) {
		send(MENU, TYPES.menu, { recipes });
		drawSidebar();
		go(History.current().url);
	}

	return {
		get cells() {
			return cells;
		},
		heard,
		answer: () => {
			// What an answer makes the browser say waits for the next one.
			const now = waiting;
			waiting = [];
			for (const ev of now) react(ev);
		},
		go,
		add: (c) => {
			cells.push(c);
			drawSidebar();
			if (c.cls.includes("block") && c.parent === open) {
				drawRows();
				beginBlock(c.id);
			}
		},
		detach,
		look: (id, look) => {
			Object.assign(find(id) as Cell, look);
			drawSidebar();
			drawPage();
			drawCell();
		},
		classify: (id, cls) => {
			(find(id) as Cell).cls = cls;
			// The tab asks again how it opens.
			if (id !== solo) drawSidebar();
			else if (isPage(find(id)) !== (id === open)) {
				if (id === open) endPage();
				go(`/c/@${id}`);
			} else {
				drawSidebar();
				drawCell();
			}
		},
		ran: (id, run) => {
			const all = { state: "going", began: 1, ended: null, error: "", ...run };
			send(RUNS, TYPES.runs, { runs: [{ cell: id, ...all }] }, RUNS_RAN);
		},
		run: (id, state, error = "") => {
			const c = find(id) as Cell;
			const drew = !c.starting && c.state !== "failed";
			Object.assign(c, { state, error, starting: false });
			if (id !== open) {
				drawBlock(id);
				return;
			}
			// Its Blocks end with it, and all they drew.
			if (state === "failed" || !drew) {
				endPage();
				beginPage(id);
			} else drawPage();
		},
		at,
		close: () => {
			erase([]);
			tree.unwatchAll();
			tree.setSender(null);
		},
	};
}

/** What the prose Block draws: an editor for its text, empty at first. */
const PROSE_DRAWS: Cell["draws"] = {
	text: ["Markdown", { value: "", readonly: false }],
};
