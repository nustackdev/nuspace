// The contract with Python: every address, type, prop, event and command the
// two sides share, spelled here and nowhere else.
//
// One tree per window:
//
//   nav                        History, of the kit
//   menu                       the Recipes that `+` and `/` offer
//   sidebar                    the Pages, as far as they are unfolded
//   solo                       which Page fills the stage
//   pages/<run>                a Run of a Page
//   pages/<run>/<run>          a Run of a Block, and in it whatever it draws
//
// All ids are ids of Cells, but the two `<run>` in addresses. A run node
// without the prop `cell` is not drawn: a late frame of an ended Run can bring
// back an empty one. Props come off the wire as they are, so read them with
// the hooks of the kit, which coerce.

import type { Path } from "@nustackdev/ui-core";
import { emit, register as kitRegister, type NodeEntry } from "@nustackdev/ui-kit";

// -- Addresses ----------------------------------------------------------------

export const NAV: Path = ["nav"];
export const MENU: Path = ["menu"];
export const SIDEBAR: Path = ["sidebar"];
export const SOLO: Path = ["solo"];
export const PAGES: Path = ["pages"];

/** The id of `/`, the Cell above all others. */
export const ROOT = "root";

/** The address of a Page: a permalink, which the server replaces by its path. */
export function pageHref(page: string): string {
	return `/c/@${encodeURIComponent(page)}`;
}

// -- Types --------------------------------------------------------------------

/** The node types of nuspace, as `_wire_type` spells them in Python. */
export const TYPES = {
	menu: "Menu",
	sidebar: "Sidebar",
	solo: "Solo",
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

/** How a Page looks where it is listed. */
export type Look = { name: string; icon: string };

/** `in/<id>`: the Pages directly in this Page, or in `ROOT`, in order. Null once it is folded. */
export const inProp = (id: string) => `in/${id}` as const;
/** `page/<id>`: the `Look` of a Page that is listed. */
export const pageProp = (id: string) => `page/${id}` as const;

export type SidebarProps = {
	[branch: `in/${string}`]: string[] | null;
	[page: `page/${string}`]: Look;
	unfolded: string[];
};

/** Neither prop yet: booting. Both "": a space with no Pages. */
export type SoloProps = {
	/** The Page that fills the stage, "" for none. */
	page: string;
	/** The address that leads nowhere, "" for none. */
	missing: string;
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

/** A Page above another one. */
export type Crumb = Look & { id: string };

/** One row of a Page. */
export type Row = { kind: "block"; block: string };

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

/** What the kind of a Page says once, before its first rows. A switch that isn't there is off. */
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
		/** The Pages above, top first. */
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
	Sidebar: {
		"page.fold": { page: string; open: boolean };
		/** Answered by the command `page.added`. */
		"page.add": { token: string; recipe: string; parent: string };
	};
	Pages: {
		"page.restart": { page: string };
	};
	PageRun: {
		/** After a Block, null for the top. Answered by the command `membership.added`. */
		"membership.add": { token: string; recipe: string; after: string | null };
		"membership.remove": { blocks: string[] };
		/** The Undo of a remove: each comes back where it was. */
		"membership.restore": { blocks: string[] };
		"block.restart": { block: string };
		/** Not for each pixel: ./page/viewport/scroll.ts. */
		"viewport.scrolled": ScrollState;
		/** As it opens, and with every other size. */
		"viewport.resized": SizeState;
	};
};

/** Send an event of the sidebar. */
export function emitSidebar<E extends keyof Events["Sidebar"]>(
	event: E,
	fields: Events["Sidebar"][E],
): void {
	emit(SIDEBAR, event, fields);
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

/** On the Sidebar, the answer to `page.add`. Its handler is `added`, ./answers.ts. */
export const PAGE_ADDED = "page.added";
/** On a PageRun, the answer to `membership.add`, before the rows that hold the Block. */
export const BLOCK_ADDED = "membership.added";

// And on a PageRun `VIEWPORT.scrollTo` with a `ScrollCommand`, and
// `VIEWPORT.follow` with `{mode: Follow}`. The program reads `VIEWPORT.scroll`
// and `VIEWPORT.size` as fields of the node: a `ScrollState` and a
// `SizeState`, null before the first event.

/** One of `page` and `error` is "". */
export type PageAdded = { token: string; page: string; error: string };
/** One of `block` and `error` is "". */
export type BlockAdded = { token: string; block: string; error: string };
