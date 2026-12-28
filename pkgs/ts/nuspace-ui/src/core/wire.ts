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

/** The one prop a Page writes on its own node, the whole list each time. */
export const ROWS = "arrangement.rows";

export type PageRunProps = RunProps &
	Look & {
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

/** One of `page` and `error` is "". */
export type PageAdded = { token: string; page: string; error: string };
/** One of `block` and `error` is "". */
export type BlockAdded = { token: string; block: string; error: string };
