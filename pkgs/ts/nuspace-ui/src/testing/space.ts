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
// What is open is what the browser says it shows. A test that mounts no shell
// to say it has `opens`, or `open` later on.

import {
	type ChainLevel,
	decode,
	encode,
	type Frame,
	OPS,
	type Path,
	tree,
} from "@nustackdev/nu-ui";
import { landed } from "../core/frames";
import {
	ADDRESS_FOUND,
	ARRANGEMENT,
	type At,
	type BlockRunProps,
	CELLS,
	type CellProps,
	type Crumb,
	cellProp,
	DESKS,
	type Desk,
	deskProp,
	type Item,
	type ItemsWrite,
	inProp,
	type KindProps,
	type LastRun,
	LISTED,
	type Link,
	type Links,
	type ListedCell,
	type Look,
	MEMBERSHIP,
	MENU,
	PAGE_ADDED,
	PAGES,
	PAGES_LISTED,
	type PageRunProps,
	REFUSED,
	type Recipe,
	ROOT,
	type Row,
	RUNS,
	RUNS_RAN,
	type RunState,
	SIDEBAR,
	TYPES,
	VIEW,
	VIEWERS,
	VIEWPORT,
} from "../core/wire";
import { rowKey } from "../page/layout/model";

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
	/** What a Block draws: nodes of nu-ui, by name. */
	draws: Record<string, [type: string, props: Record<string, unknown>]>;
	/** What a Page says of its kind before its rows. */
	kind: KindProps;
	/** How the Blocks of a Page sit. Those in none come last, each in a row of its own. */
	rows: Row[];
};

type More = Partial<Omit<Cell, "id" | "parent">>;

/** The kind of Page nuspace brings, a document. */
export const DOC: KindProps = {
	[VIEW.width]: "doc",
	[VIEW.frame]: "full",
	[VIEW.gutter]: true,
	[ARRANGEMENT.kind]: "layout",
	[ARRANGEMENT.enabled]: true,
	[MEMBERSHIP.addEnabled]: true,
	[MEMBERSHIP.removeEnabled]: true,
	[VIEWPORT.scrollEnabled]: true,
};

/** One whose Blocks are in the order of the space. */
export const LIST: KindProps = { ...DOC, [ARRANGEMENT.kind]: "list" };

/** A Page named as its id, a document unless it says its `kind`. */
export function page(id: string, parent: string = ROOT, more: More = {}): Cell {
	return cell(id, parent, ["page", "mp-proc"], { spec: "nuspace.page", ...more });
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
	return {
		id,
		name: id,
		icon: "",
		parent,
		cls,
		spec: "",
		...run,
		draws: {},
		kind: DOC,
		rows: [],
		...more,
	};
}

/** `rows` with each of `ids` once and no other, as page/arrangement/rows.py does it. */
function shownRows(rows: Row[], ids: string[]): Row[] {
	const left = new Set(ids);
	const take = (held: string[]) => held.filter((id) => left.delete(id));
	const alone = (held: Iterable<string>): Row[] =>
		[...held].map((block) => ({ kind: "block", block }));
	const kept = rows.flatMap((row): Row[] => {
		if (row.kind === "block") return alone(take([row.block]));
		const columns = row.columns
			.map((c) => ({ ...c, blocks: take(c.blocks) }))
			.filter((c) => c.blocks.length);
		const held = columns.flatMap((c) => c.blocks);
		if (held.length < 2) return alone(held);
		const total = columns.reduce((sum, c) => sum + c.share, 0);
		return [{ kind: "strip", columns: columns.map((c) => ({ ...c, share: c.share / total })) }];
	});
	return [...kept, ...alone(left)];
}

/** `rows` with `id` where `at` says: below one in its column when that is in a strip, but for the last of all. */
function placedAt(rows: Row[], id: string, at: At): Row[] {
	const one: Row = { kind: "block", block: id };
	const { after, before, rows: all } = at as { after?: string; before?: string; rows?: Row[] };
	if (all) return all;
	if (!after) {
		const nr = rows.findIndex((r) => rowKey(r) === before);
		return nr < 0 ? [...rows, one] : [...rows.slice(0, nr), one, ...rows.slice(nr)];
	}
	const last = rows.flatMap((r) =>
		r.kind === "block" ? r.block : r.columns.flatMap((c) => c.blocks),
	);
	return rows.flatMap((row): Row[] => {
		if (row.kind === "block") return row.block === after ? [row, one] : [row];
		if (!row.columns.some((c) => c.blocks.includes(after))) return [row];
		if (last.at(-1) === after) return [row, one];
		const below = (b: string) => (b === after ? [b, id] : [b]);
		return [
			{ ...row, columns: row.columns.map((c) => ({ ...c, blocks: c.blocks.flatMap(below) })) },
		];
	});
}

/** How many children a branch has at first, and more each time. Fewer than a real one. */
export const STEP = 5;

/** The Recipes nuspace brings. */
export const RECIPES: Recipe[] = [
	{
		id: "nuspace.page",
		title: "Empty",
		icon: "lucide:file-text",
		group: "",
		about: "An empty page. Add blocks with /, or nest pages under it.",
		docs: "",
		args: [{ name: "width", type: "str", default: null, required: false }],
		is_page: true,
		is_block: false,
		writes: "",
	},
	{
		id: "nuspace.markdown",
		title: "Prose",
		icon: "lucide:type",
		group: "text",
		about: "Text a person reads and edits, kept as markdown.",
		docs: "",
		args: [{ name: "text", type: "str", default: "''", required: false }],
		is_page: false,
		is_block: true,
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
	/** Have these open and no others, as when the browser says so. */
	open: (...cells: string[]) => void;
	/** Another window or an agent adds a Cell. */
	add: (cell: Cell) => void;
	/** A Cell is detached. */
	detach: (id: string) => void;
	/** A Cell gets another name or icon. */
	look: (id: string, look: { name?: string; icon?: string }) => void;
	/** A Cell gets another class. */
	classify: (id: string, cls: string[]) => void;
	/** Another window puts the Blocks of the open Page into these rows. */
	arrange: (id: string, rows: Row[]) => void;
	/** Another window changes the desks: all of them, in order. */
	desk: (desks: Record<string, Desk>) => void;
	/** Something that was asked of the open Page isn't done. */
	refuse: (id: string, error: string) => void;
	/** The open Page says something else of itself. */
	says: (id: string, kind: KindProps) => void;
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
	/** The desks of the space, in order. */
	desks?: Record<string, Desk>;
	/** The Cells that are open from the start. */
	opens?: string[];
	/** Leave the window booting: the nodes are there and nothing is in them. */
	booting?: boolean;
};

/** Open a window on a space. */
export function openSpace(options: SpaceOptions = {}): Space {
	const { recipes = RECIPES, booting = false } = options;
	let cells = (options.cells ?? []).map((c) => ({ ...c }));
	let unfolded = [...(options.unfolded ?? [])];
	/** By Cell, how many of its children show, when not the first ones. */
	const limits = new Map<string, number>();
	/** What the browser shows, and of that what is shown as it is. */
	let asked: string[] = [];
	let shown: string[] = [];
	/** The Runs of the open Pages and of the Blocks on them, by Cell. */
	const runs = new Map<string, string>();
	/** By path, the Cell that was there. */
	const heard: Heard[] = [];
	/** The Cells that were detached. */
	const gone = new Map<string, Cell>();
	let waiting: Heard[] = [];
	let count = 0;
	let desks: Record<string, Desk> = { ...options.desks };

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
	/** Whether `id` is a Page that is open. */
	const runsHere = (id: string) => runs.has(id) && !find(id)?.cls.includes("block");

	// -- Sending frames

	const frame = (f: Frame) => {
		// Through the codec, so only what fits on the wire arrives.
		tree.dispatch(decode(encode(f)));
		landed();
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

	const PAGE_EVENTS = [
		ARRANGEMENT.place,
		ARRANGEMENT.nearEdge,
		MEMBERSHIP.add,
		MEMBERSHIP.remove,
		MEMBERSHIP.restore,
		"block.restart",
	];

	const at = (id: string): Path | null => {
		const run = runs.get(id);
		if (!run) return null;
		const c = find(id);
		return c?.cls.includes("block")
			? [...PAGES, runs.get(c.parent) as string, run]
			: [...PAGES, run];
	};
	/** The open Page whose Run is drawn at `path`. */
	const pageAt = (path: Path) => [...runs].find(([, run]) => run === path[1])?.[0];
	const begin = (id: string) => runs.set(id, `run-${++count}`);

	const rowsOf = (c: Cell) =>
		shownRows(
			c.rows,
			inside(c.id, "block").map((b) => b.id),
		);

	const drawRows = (id: string) => {
		const path = at(id);
		const c = find(id);
		if (!path || !c || c.starting || c.state === "failed") return;
		if (c.kind[ARRANGEMENT.kind] === "layout")
			send(path, TYPES.pageRun, { [ARRANGEMENT.rows]: rowsOf(c) });
		if (c.kind[ARRANGEMENT.kind] !== "list") return;
		// All of it each time, where a real one sends what changed.
		const ids = inside(id, "block").map((b) => b.id);
		send(path, TYPES.pageRun, { ids, after: "" }, ARRANGEMENT.insert);
		const there = (tree.getIn(path)?.props[LISTED] ?? []) as string[];
		const gone = there.filter((b) => !ids.includes(b));
		if (gone.length) send(path, TYPES.pageRun, { ids: gone }, ARRANGEMENT.remove);
	};

	/** Put a Cell on the open Page `id`, where `at` says. */
	const put = (id: string, moved: Cell, at: At) => {
		const c = find(id) as Cell;
		const from = moved.parent;
		cells = cells.filter((x) => x !== moved);
		const rows = shownRows(
			c.rows,
			inside(id, "block").map((b) => b.id),
		);
		c.rows = placedAt(rows, moved.id, at);
		moved.parent = id;
		const { after, before } = at as { after?: string; before?: string };
		// The order of the space says something only for a List.
		const list = c.kind[ARRANGEMENT.kind] === "list";
		const nr = list ? cells.findIndex((x) => x.id === (after ?? before)) : -1;
		cells.splice(nr < 0 ? cells.length : nr + (after ? 1 : 0), 0, moved);
		drawRows(id);
		if (from === id && runs.has(moved.id)) return;
		beginBlock(moved.id);
		drawRows(from);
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

	const drawPage = (id: string) => {
		const path = at(id);
		const c = find(id);
		if (!path || !c) return;
		const trail: Crumb[] = above(c.id).map((p) => ({ id: p.id, ...lookOf(p) }));
		const { state, error } = c;
		const props: PageRunProps = { cell: c.id, state, error, ...lookOf(c), trail };
		send(path, TYPES.pageRun, props);
	};

	const beginPage = (id: string) => {
		begin(id);
		drawPage(id);
		const c = find(id);
		if (!c || c.starting || c.state === "failed") return;
		send(at(id) as Path, TYPES.pageRun, c.kind);
		watch(at(id) as Path, ...PAGE_EVENTS);
		drawRows(id);
		for (const b of inside(id, "block")) beginBlock(b.id);
	};

	const endPage = (id: string) => {
		const path = at(id);
		if (!path) return;
		unwatch(path, ...PAGE_EVENTS);
		erase(path);
		runs.delete(id);
		for (const b of inside(id, "block")) runs.delete(b.id);
	};

	// -- The tab

	/** What a list says of a Cell, null for one that isn't in the space. */
	const listed = (id: string): ListedCell | null => {
		const c = find(id);
		if (!c) return null;
		return { ...lookOf(c), inside: inside(id).length > 0 };
	};

	/** The Cells that a link on a desk leads to. */
	const onDesks = () =>
		Object.values(desks)
			.flatMap((d) => d.items)
			.flatMap((i): Links[] => (i.kind === "cell" ? [i] : i.columns.flatMap((c) => c.panes)))
			.flatMap(({ original, recent }) => [original.cell, ...(recent ? [recent.cell] : [])]);

	/** Those that are others now, and their order. */
	const drawDesks = (next: Record<string, Desk>) => {
		const props: Record<string, unknown> = { order: Object.keys(next) };
		for (const id of new Set([...Object.keys(desks), ...Object.keys(next)]))
			if (desks === next || desks[id] !== next[id]) props[deskProp(id)] = next[id] ?? null;
		desks = next;
		send(DESKS, TYPES.desks, props);
		drawSidebar();
	};

	/** The whole tree: what is folded now goes out as null. */
	const drawSidebar = (folded: string[] = []) => {
		const props: Record<string, unknown> = {};
		for (const id of folded) props[inProp(id)] = null;
		for (const id of [ROOT, ...unfolded, ...shown]) {
			const limit = limits.get(id) ?? STEP;
			const next = inside(id)
				.slice(0, limit)
				.map((c) => c.id);
			props[inProp(id)] = { cells: next, more: inside(id).length > limit };
			for (const id of next) props[cellProp(id)] = listed(id);
		}
		for (const id of onDesks()) props[cellProp(id)] = listed(id);
		send(CELLS, TYPES.cells, props);
		send(SIDEBAR, TYPES.sidebar, { unfolded });
	};

	/** A Cell that is open, where it is shown as it is. */
	const drawCell = (id: string) => {
		const c = find(id) as Cell;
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

	/** The Cell that an address names, "" for none. */
	const named = (address: string): string => {
		if (address === "/") return inside(ROOT).find(isPage)?.id ?? "";
		return cells.find((c) => pathOf(c.id) === address)?.id ?? "";
	};

	/** Have these open: what is a Page runs, the others are shown as they are. */
	const show = (next: string[]) => {
		const there = next.filter(find);
		const plain = there.filter((id) => !isPage(find(id)));
		for (const id of asked)
			if (runsHere(id) && (!there.includes(id) || plain.includes(id))) endPage(id);
		for (const id of shown) if (!plain.includes(id)) erase([...CELLS, id]);
		// Only on the way in, so what is folded later stays so.
		const fresh = there.filter((id) => !asked.includes(id));
		unfolded = [...new Set([...unfolded, ...fresh.flatMap(above).map((c) => c.id)])];
		asked = next;
		shown = plain;
		drawSidebar();
		for (const id of plain) drawCell(id);
		for (const id of there) if (isPage(find(id)) && !runs.has(id)) beginPage(id);
		send(VIEWERS, TYPES.viewers, { missing: next.filter((id) => !find(id)) });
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
		if (found.is_page) return page(id, parent, { name });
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
				keep(ev);
				break;
			case "viewers.open":
				show((ev.cells as Link[]).map((link) => link.cell));
				break;
			case "address.find": {
				const address = text("address");
				send(VIEWERS, TYPES.viewers, { address, cell: named(address) }, ADDRESS_FOUND);
				break;
			}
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
			case "cell.move": {
				const moved = find(text("cell")) as Cell;
				cells = cells.filter((c) => c !== moved);
				const from = moved.parent;
				moved.parent = text("into");
				const at = cells.findIndex((c) => c.id === ev.before);
				cells.splice(at < 0 ? cells.length : at, 0, moved);
				if (moved.cls.includes("block") && from !== moved.parent) endBlock(moved.id);
				for (const id of new Set([from, moved.parent])) if (runsHere(id)) drawRows(id);
				if (moved.cls.includes("block") && runsHere(moved.parent)) beginBlock(moved.id);
				drawSidebar();
				break;
			}
			case "desk.create": {
				const { name, items } = ev as unknown as Desk;
				drawDesks({ ...desks, [text("desk")]: { name, items } });
				break;
			}
			case "desk.rename": {
				const id = text("desk");
				drawDesks({ ...desks, [id]: { ...desks[id], name: text("name") } });
				break;
			}
			case "desk.delete": {
				const { [text("desk")]: _, ...left } = desks;
				drawDesks(left);
				break;
			}
			case "desk.move": {
				const { [text("desk")]: moved, ...left } = desks;
				const next = Object.entries(left);
				const at = next.findIndex(([id]) => id === ev.before);
				next.splice(at < 0 ? next.length : at, 0, [text("desk"), moved]);
				drawDesks(Object.fromEntries(next));
				break;
			}
			case "items.write": {
				const next = { ...desks };
				for (const { desk, sets, deletes, order } of ev.writes as ItemsWrite[]) {
					const held = new Map(next[desk].items.map((i) => [i.id, i]));
					for (const id of deletes) held.delete(id);
					for (const [id, item] of Object.entries(sets)) held.set(id, { id, ...item } as Item);
					const items = order.map((id) => held.get(id) as Item);
					next[desk] = { ...next[desk], items };
				}
				drawDesks(next);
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
				if (!runsHere(id)) break;
				endPage(id);
				Object.assign(find(id) as Cell, { state: "going", error: "" });
				beginPage(id);
				break;
			}
			case MEMBERSHIP.add: {
				const path = ev.at;
				const open = pageAt(path);
				if (!open) break;
				const made = make(text("recipe"), open);
				const failed = typeof made === "string";
				const answer = { block: failed ? "" : made.id, error: failed ? made : "" };
				send(path, TYPES.pageRun, { token: ev.token, ...answer }, MEMBERSHIP.added);
				if (!failed) put(open, { ...made, parent: "" }, ev.spot as At);
				break;
			}
			case ARRANGEMENT.place: {
				const open = pageAt(ev.at);
				let spot = ev.spot as At;
				if (open && "rows" in spot) arrange(open, spot.rows as Row[]);
				for (const id of ev.blocks as string[]) {
					const moved = find(id);
					const old = at(id);
					if (!open || !moved) continue;
					if (old && moved.parent !== open) erase(old);
					put(open, moved, spot);
					// The next one goes after this one.
					if ("after" in spot) spot = { after: id };
				}
				drawSidebar();
				break;
			}
			case "pages.list": {
				const own = find(text("cell"))?.parent;
				const some = cells
					.filter((c) => isPage(c) && c.id !== own)
					.map((c) => ({ id: c.id, path: pathOf(c.id), ...lookOf(c) }));
				const from = some.findIndex((p) => p.id === ev.after) + 1;
				const pages = some.slice(from, from + STEP);
				const after = from + STEP < some.length ? pages[pages.length - 1].id : "";
				send(CELLS, TYPES.cells, { token: ev.token, pages, after }, PAGES_LISTED);
				break;
			}
			case MEMBERSHIP.restore: {
				const open = pageAt(ev.at);
				let spot = ev.spot as At;
				for (const id of ev.blocks as string[]) {
					const back = gone.get(id);
					if (!open || !back) continue;
					put(open, { ...back, parent: "" }, spot);
					if ("after" in spot) spot = { after: id };
				}
				break;
			}
			case MEMBERSHIP.remove:
				for (const id of ev.blocks as string[]) detach(id);
				break;
			case "block.restart":
				Object.assign(find(text("block")) as Cell, { state: "going", error: "" });
				beginBlock(text("block"));
				break;
		}
	};

	const hear = (ref: Path, payload: unknown) => {
		// Where on a Page is said as `at` too, and is kept beside.
		const said = payload as Record<string, unknown>;
		const ev = { ...said, ...(said.at ? { spot: said.at } : null), at: ref } as Heard;
		heard.push(ev);
		waiting.push(ev);
	};

	// -- What others do to the space

	const arrange = (id: string, rows: Row[]) => {
		(find(id) as Cell).rows = rows;
		drawRows(id);
	};

	const detach = (id: string) => {
		const c = find(id);
		if (!c) return;
		if (c.cls.includes("block")) endBlock(id);
		else if (runsHere(id)) endPage(id);
		cells = cells.filter((x) => x.id !== id);
		gone.set(id, c);
		drawRows(c.parent);
		show(asked);
	};

	// -- Starting

	tree.setSender((f) => {
		const sent = decode(encode(f));
		if (sent.op === OPS.notify) hear(sent.ref, sent.payload);
		if (sent.op === OPS.batch)
			for (const [ref, payload] of sent.payload as [Path, unknown][]) hear(ref, payload);
	});
	erase([]);
	init(VIEWERS, TYPES.viewers);
	init(DESKS, TYPES.desks);
	init(MENU, TYPES.menu);
	init(SIDEBAR, TYPES.sidebar);
	init(CELLS, TYPES.cells);
	init(RUNS, TYPES.runs);
	init(PAGES, TYPES.pages);
	watch(VIEWERS, "viewers.open", "address.find");
	watch(DESKS, "desk.create", "desk.rename", "desk.move", "desk.delete", "items.write");
	watch(SIDEBAR, "cell.fold", "page.add", "cell.move");
	watch(CELLS, "cell.more", "pages.list");
	watch(PAGES, "page.restart");
	if (!booting) {
		send(MENU, TYPES.menu, { recipes });
		show(options.opens ?? []);
		drawDesks(desks);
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
		open: (...ids) => show(ids),
		add: (c) => {
			cells.push(c);
			show(asked);
			if (c.cls.includes("block") && runsHere(c.parent)) {
				drawRows(c.parent);
				beginBlock(c.id);
			}
		},
		detach,
		arrange,
		desk: drawDesks,
		look: (id, look) => {
			Object.assign(find(id) as Cell, look);
			for (const open of asked) if (runsHere(open)) drawPage(open);
			show(asked);
		},
		classify: (id, cls) => {
			(find(id) as Cell).cls = cls;
			show(asked);
		},
		refuse: (id, error) => send(at(id) as Path, TYPES.pageRun, { error }, REFUSED),
		says: (id, kind) => send(at(id) as Path, TYPES.pageRun, kind),
		ran: (id, run) => {
			const all = { state: "going", began: 1, ended: null, error: "", ...run };
			send(RUNS, TYPES.runs, { runs: [{ cell: id, ...all }] }, RUNS_RAN);
		},
		run: (id, state, error = "") => {
			const c = find(id) as Cell;
			const drew = !c.starting && c.state !== "failed";
			Object.assign(c, { state, error, starting: false });
			if (!runsHere(id)) {
				drawBlock(id);
				return;
			}
			// Its Blocks end with it, and all they drew.
			if (state === "failed" || !drew) {
				endPage(id);
				beginPage(id);
			} else drawPage(id);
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
