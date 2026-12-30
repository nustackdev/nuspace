// The contract with Python: every address, type, prop, event and command the
// two sides share, spelled here and nowhere else.
//
// One tree per window:
//
//   viewers                    what the window shows, wherever that is
//   desks                      the desks of the space, the same in all windows
//   menu                       the Recipes that `+` and `/` offer
//   sidebar                    which Cells are unfolded
//   cells                      the Cells that are listed, wherever that is
//   cells/<cell>               a Cell that is open, when it is shown as it is
//   runs                       how the last Run of each Cell does
//   pages/<run>                a Run of a Page
//   pages/<run>/<run>          a Run of a Block, and in it whatever it draws
//
// Whether a Cell opens as a Page or as itself is the server's to say: the
// window names the Cell, and its Viewer draws the place it gets, a `pages/<run>`
// or a `cells/<cell>`. All ids are ids of Cells, but the two `<run>`. A run node
// without the prop `cell` is not drawn: a late frame of an ended Run can bring
// back an empty one. Props come off the wire as they are, so read them with
// the hooks of the kit, which coerce.

import type { Path } from "@nustackdev/ui-core";
import { emit, register as kitRegister, type NodeEntry, serializeQuery } from "@nustackdev/ui-kit";

// -- Addresses ----------------------------------------------------------------

export const VIEWERS: Path = ["viewers"];
export const DESKS: Path = ["desks"];
export const MENU: Path = ["menu"];
export const SIDEBAR: Path = ["sidebar"];
export const CELLS: Path = ["cells"];
export const RUNS: Path = ["runs"];
export const PAGES: Path = ["pages"];

/** The id of `/`, the Cell above all others. */
export const ROOT = "root";

/** What a Cell is called on the screen. The root has no name of its own. */
export function nameOf(cell: string, name: string): string {
	return cell === ROOT ? "/" : name;
}

/** What a Page is opened with, as in `?team=a`. */
export type Params = Record<string, string>;

/** A Cell, and the params it shows with. */
export type Link = { cell: string; params: Params };

export function withQuery(address: string, params: Params): string {
	const query = serializeQuery(params);
	return query ? `${address}?${query}` : address;
}

/** The address of a Cell by its id, which survives renames and moves. The router says it by its path once it shows. */
export function cellHref(cell: string, params: Params = {}): string {
	return withQuery(`/c/@${encodeURIComponent(cell)}`, params);
}

// -- Types --------------------------------------------------------------------

/** The node types of nuspace, as `_wire_type` spells them in Python. */
export const TYPES = {
	viewers: "Viewers",
	desks: "Desks",
	menu: "Menu",
	sidebar: "Sidebar",
	cells: "Cells",
	cell: "Cell",
	runs: "Runs",
	pages: "Pages",
	pageRun: "PageRun",
	blockRun: "BlockRun",
} as const;

export type NodeType = (typeof TYPES)[keyof typeof TYPES];

/** Register what draws a node type and answers its commands. */
export function register(type: NodeType, entry: NodeEntry): void {
	kitRegister(type, entry);
}

// -- Props --------------------------------------------------------------------

/** A Recipe, as `+` (`page`) or `/` (`block`) offers it. */
export type Recipe = {
	id: string;
	title: string;
	/** `lucide:<name>` or `emoji:<char>`, "" for none. */
	icon: string;
	about: string;
	menu: "page" | "block";
	/** `prose` for the Recipe that typing on the input line uses, else "". */
	writes: string;
};

export type MenuProps = {
	/** In the order to show. */
	recipes: Recipe[];
};

/** How a Cell looks wherever it shows. */
export type Look = {
	name: string;
	/** As that of a `Recipe`. What shows for none is ../icon/CellIcon.tsx. */
	icon: string;
	/** What it is, in a word: `page` for one that opens as a Page, `block`, else a word of its class, `folder` or `cell`. */
	kind: string;
	/** The id of its Spec, "" for none. */
	spec: string;
};

export type SidebarProps = {
	/** The Cells that are unfolded. */
	unfolded: string[];
};

/** The first children of a Cell, in order, and whether there are more. */
export type Branch = { cells: string[]; more: boolean };
/**
 * A Cell in a list: whether it has children, and whether it is one that stays
 * where it is, as all in it does. Those are Blocks, `/sys` and `/web`.
 */
export type ListedCell = Look & { inside: boolean; fixed: boolean };

/** `in/<id>`: the `Branch` of a Cell that is unfolded or open as it is, and of `ROOT`. Null once it is neither. */
export const inProp = (id: string) => `in/${id}` as const;
/** `cell/<id>`: a `ListedCell`, for each in a branch or on a desk. */
export const cellProp = (id: string) => `cell/${id}` as const;

export type CellsProps = {
	[branch: `in/${string}`]: Branch | null;
	/** Null for one on a desk that isn't in the space. */
	[cell: `cell/${string}`]: ListedCell | null;
};

/** Not there yet: the server doesn't listen, as the window is starting. */
export type ViewersProps = {
	/** Of the Cells that are open, those that aren't in the space. */
	missing: string[];
};

/**
 * What a Cell on a desk is held by: the link that was put there, and the one
 * that was followed in it since, which is what shows (web/items.py).
 */
export type Links = { original: Link; recent?: Link };
/** `share` is the part of the height it takes. Those of a column add up to 1. */
export type Pane = Links & { share: number };
/** Panes on top of each other. `width` is in px, the default one without. */
export type Column = { width?: number; panes: Pane[] };
/** One Cell on a desk, alone. */
export type CellItem = Links & { id: string; kind: "cell" };
/** Columns side by side: two panes or more, and each Cell once. */
export type Strip = { id: string; kind: "strip"; columns: Column[] };
export type Item = CellItem | Strip;
/** Its items from top to bottom. */
export type Desk = { name: string; items: Item[] };

/** `desk/<id>`: a `Desk`, null once it is deleted. */
export const deskProp = (id: string) => `desk/${id}` as const;

export type DesksProps = {
	/** The desks as the sidebar has them. Not there until the server says it. */
	order?: string[];
	[desk: `desk/${string}`]: Desk | null;
};

/** An item without its id, which is what it is kept by. */
export type KeptItem = Omit<CellItem, "id"> | Omit<Strip, "id">;
/** What changes on one desk: items set or new, ids gone, and all ids in their order. */
export type ItemsWrite = {
	desk: string;
	sets: Record<string, KeptItem>;
	deletes: string[];
	order: string[];
};

/** How a Run is doing. */
export type RunState = "going" | "ok" | "failed";

/** What whoever gives the place writes on the node of a Run. */
export type RunProps = {
	cell: string;
	state: RunState;
	/** "" unless failed. */
	error: string;
};

/** A Cell above another one. */
export type Crumb = Look & { id: string };

/** A Cell shown as it is. What is very long is cut. */
export type CellProps = Look & {
	/** The Cells above, top first. */
	trail: Crumb[];
	cls: string[];
	/** Of its Spec, "" without one. */
	version: string;
	attributes: [name: string, value: string][];
	/** Python source, "" for none. */
	args: string;
};

/** Blocks on top of each other, in a strip. `share` is the part of the width it takes. */
export type BlockColumn = { blocks: string[]; share: number };

/**
 * One row of a Page (page/arrangement/rows.py): a Block alone, or a strip of
 * columns side by side, whose shares add up to 1. The Page sends each of its
 * Blocks once, no column without one, and no strip with only one.
 */
export type Row = { kind: "block"; block: string } | { kind: "strip"; columns: BlockColumn[] };

/** The rows of a Page, the whole list each time. */
export const ROWS = "arrangement.rows";

/** What a person can do with the Blocks, by the kind of the Page. */
export const MEMBERSHIP = {
	addEnabled: "membership.add.enabled",
	removeEnabled: "membership.remove.enabled",
} as const;

/** How a Page looks, by its kind. */
export const VIEW = {
	width: "view.width",
	frame: "view.frame",
	gutter: "view.gutter",
} as const;

/** The most a Page takes: `doc` to read, `board` for a dashboard, `full` for all there is. */
export type Width = "doc" | "board" | "full";
/** What is around a Block: its menu and its `+`, or nothing. */
export type Frame = "full" | "bare";

/** The scroll and the size of a Page on the screen: its props, events, commands and reads. */
export const VIEWPORT = {
	scrollEnabled: "viewport.scroll.enabled",
	screenEnabled: "viewport.screen.enabled",
	virtualizeEnabled: "viewport.virtualize.enabled",
	scrolled: "viewport.scrolled",
	resized: "viewport.resized",
	scrollTo: "viewport.scroll_to",
	follow: "viewport.follow",
	scroll: "viewport.scroll",
	size: "viewport.size",
} as const;

/**
 * What the kind of a Page says once, before its first rows. An `enabled` that
 * isn't there is off. Those of `view` have the defaults of `Page` in Python:
 * `doc`, `full` and a gutter.
 */
export type KindProps = {
	[MEMBERSHIP.addEnabled]?: boolean;
	[MEMBERSHIP.removeEnabled]?: boolean;
	[VIEW.width]?: Width;
	[VIEW.frame]?: Frame;
	/** Empty space under the last Block. */
	[VIEW.gutter]?: boolean;
	/** It hears `viewport.scrolled`, and reads `viewport.scroll`. */
	[VIEWPORT.scrollEnabled]?: boolean;
	/** It hears `viewport.resized`, and reads `viewport.size`. */
	[VIEWPORT.screenEnabled]?: boolean;
	/** Only the Blocks near the view are drawn. */
	[VIEWPORT.virtualizeEnabled]?: boolean;
	/** How it begins. The command of that name changes it. */
	[VIEWPORT.follow]?: Follow;
};

export type PageRunProps = RunProps &
	Look &
	KindProps & {
		/** The Cells above, top first. */
		trail: Crumb[];
		/** Not there until the Page has drawn. */
		[ROWS]?: Row[];
	};

/** The class of a Block that is prose. */
export const PROSE = "prose";

export type BlockRunProps = RunProps & {
	/** The class of the Cell. */
	cls: string[];
};

// -- The viewport of a Page ------------------------------------------------------

/** Where it is scrolled to, in px: `top` goes from 0 to `max`, `height` is in view. */
export type ScrollState = { top: number; height: number; max: number };
export type SizeState = { w: number; h: number };
/** `bottom` keeps the end in view as the Page grows, until the person scrolls up. */
export type Follow = "none" | "bottom";
/** The command `viewport.scroll_to`, applied once for each `seq`. `block` is for `to: "block"`. */
export type ScrollCommand = {
	to: "top" | "bottom" | "block";
	block: string;
	smooth: boolean;
	seq: string;
};

// -- Events -------------------------------------------------------------------

/** What each node type tells the server, by event. */
export type Events = {
	Viewers: {
		/** All that the window shows, each Cell once: when the server listens, and when it is another list. */
		"viewers.open": { cells: Link[] };
		/** Which Cell an address names: a path, or "/". Answered by the command `address.found`. */
		"address.find": { address: string };
	};
	Desks: {
		/** Last. The ids are made here. */
		"desk.create": { desk: string } & Desk;
		"desk.rename": { desk: string; name: string };
		/** Right before the desk `before`, "" for last. */
		"desk.move": { desk: string; before: string };
		"desk.delete": { desk: string };
		/** On one desk or on some at once: all of it, or nothing. */
		"items.write": { writes: ItemsWrite[] };
	};
	Sidebar: {
		"cell.fold": { cell: string; open: boolean };
		/** Answered by the command `page.added`. */
		"page.add": { token: string; recipe: string; parent: string };
		/** Into `into`, right before its child `before`, "" for last. */
		"cell.move": { cell: string; into: string; before: string };
	};
	Cells: {
		/** The next children of a Cell are to show too. */
		"cell.more": { cell: string };
	};
	Pages: {
		"page.restart": { page: string };
	};
	PageRun: {
		/** The Blocks sit otherwise: all the rows. */
		"arrangement.reorder": { rows: Row[] };
		/** After a Block, null for the top. Answered by the command `membership.added`. */
		"membership.add": { token: string; recipe: string; after: string | null };
		"membership.remove": { blocks: string[] };
		/** The Undo of a remove: each comes back where it was. */
		"membership.restore": { blocks: string[] };
		/** A Block goes to another Page, as its last. */
		"membership.move": { block: string; page: string };
		"block.restart": { block: string };
		/** Not for each pixel: ../page/viewport/scroll.ts. */
		"viewport.scrolled": ScrollState;
		/** As it opens, and with every other size. */
		"viewport.resized": SizeState;
	};
};

/** Send an event about what the window shows. */
export function emitViewers<E extends keyof Events["Viewers"]>(
	event: E,
	fields: Events["Viewers"][E],
): void {
	emit(VIEWERS, event, fields);
}

/** Send an event about the desks. */
export function emitDesks<E extends keyof Events["Desks"]>(
	event: E,
	fields: Events["Desks"][E],
): void {
	emit(DESKS, event, fields);
}

/** Send an event of the sidebar. */
export function emitSidebar<E extends keyof Events["Sidebar"]>(
	event: E,
	fields: Events["Sidebar"][E],
): void {
	emit(SIDEBAR, event, fields);
}

/** Send an event about the Cells that are listed. */
export function emitCells<E extends keyof Events["Cells"]>(
	event: E,
	fields: Events["Cells"][E],
): void {
	emit(CELLS, event, fields);
}

/** Send an event about the open Pages. */
export function emitPages<E extends keyof Events["Pages"]>(
	event: E,
	fields: Events["Pages"][E],
): void {
	emit(PAGES, event, fields);
}

/** Send an event to the Page that runs at `path`. */
export function emitPage<E extends keyof Events["PageRun"]>(
	path: Path,
	event: E,
	fields: Events["PageRun"][E],
): void {
	emit(path, event, fields);
}

// -- Commands -----------------------------------------------------------------

/** On the Viewers, the answer to `address.find`. Its handler is in ./address.ts. */
export const ADDRESS_FOUND = "address.found";
/** On the Sidebar, the answer to `page.add`. Its handler is `added`, ./answers.ts. */
export const PAGE_ADDED = "page.added";
/** On a PageRun, the answer to `membership.add`, before the rows that hold the Block. */
export const BLOCK_ADDED = "membership.added";

/** On the Runs, how the last Run of some Cells does. Its handler is in ./lastRuns.ts. */
export const RUNS_RAN = "runs.ran";

// And on a PageRun `VIEWPORT.scrollTo` with a `ScrollCommand`, and
// `VIEWPORT.follow` with `{mode: Follow}`. The program reads `VIEWPORT.scroll`
// and `VIEWPORT.size` as fields of the node: a `ScrollState` and a
// `SizeState`, null before the first event.

/** `cell` is "" for an address that names none. */
export type AddressFound = { address: string; cell: string };
/** One of `page` and `error` is "". */
export type PageAdded = { token: string; page: string; error: string };
/** One of `block` and `error` is "". */
export type BlockAdded = { token: string; block: string; error: string };
/** Times are seconds since the epoch, `ended` null while it goes. `error` is "" unless failed. */
export type LastRun = {
	state: RunState | "cancelled";
	began: number;
	ended: number | null;
	error: string;
};
/** They may come out of order: one that is older than what is there is for nothing. */
export type RunsRan = { runs: (LastRun & { cell: string })[] };
