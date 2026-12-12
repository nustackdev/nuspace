// SidebarRef wire types + coercion.
//
// msgpack payloads arrive untyped, so every field is narrowed here and nowhere
// else. Everything downstream can assume these shapes.
//
// ## The tree is flat
//
// The server keeps every Plane in one dict keyed by id, and the hierarchy is
// data on the row: `parent`, and an ordered `children`. It ships the tree a
// branch at a time (`set_branch`: a parent's children in order, and the rows
// that changed), and `foldBranch` keeps the rows and the branches apart and
// joins them into one flat dict -- the sidebar walks `children` from the root,
// which is the one row whose parent is itself.
//
// There is no path to a Plane. It is addressed by id at a fixed depth however
// deep it is nested, so its permalink is /c/@<plane id> and an op carries an id.
//
// ## Two kinds of row
//
// A row says what it is in `kind`. `plane` is a Plane in the store; `space` is
// the one row the server invents so the tree has a root, with the id
// `ROOT_ID`, parenting itself. There is no grouping row: grouping is nesting,
// and a Plane with no cells works as a folder.
//
// An unknown `kind` is dropped rather than bucketed. A row whose parent this
// build has no row for is simply not in the tree.

/** What a row is. The Space, or a Plane. */
export const KIND_SPACE = "space";
export const KIND_PLANE = "plane";

export type RowKind = typeof KIND_SPACE | typeof KIND_PLANE;

const KINDS: readonly string[] = [KIND_SPACE, KIND_PLANE];

/** The Space row's id, and the `parent_id` that means "at the top". */
export const ROOT_ID = "space";

/** One row, as the server ships it. The root row is its own parent. */
export type TreeRow = {
	id: string;
	kind: RowKind;
	title: string;
	/**
	 * The plane's name in its parent. The feed's `name`, its title while the
	 * feed sends none (the title is the name).
	 */
	name: string;
	/**
	 * Whether its name starts with `.`: hidden in the sidebar unless the
	 * device shows them. The feed's `hidden`, read off the name when it sends
	 * none.
	 */
	hidden: boolean;
	parent: string;
	/** Already in sibling order. */
	children: string[];
	/** The registered Plane it was created from, "" when none. Its icon is the fallback. */
	spec: string;
	/** The plane's own `meta.icon`, "" when it has none. See ../icon/parse.ts. */
	icon: string;
	/** A protected Plane (home, settings, a service): the server refuses its delete. */
	system: boolean;
};

/** One registered Plane, as the Add plane popup offers it. Seeded at boot. */
export type Registered = {
	/** `pkg.plane` for an installed package's, what a plane made from it records as its `spec`. */
	name: string;
	label: string;
	/** The picker heading it sits under, "" for none. */
	group: string;
	/** Any spelling ../icon/parse.ts reads, "" for its gricon. */
	icon: string;
	description: string;
	/** Free strings the spec carries; the browser gives them meaning. */
	tags?: string[];
};

/** Every Plane that draws, keyed by id. What the sidebar walks. */
export type PlaneTree = Record<string, TreeRow>;

export type SidebarValue = {
	tree: PlaneTree;
	loaded: boolean;
	registered: Registered[];
};

export const EMPTY_TREE: PlaneTree = {};

// -- Tree walking ------------------------------------------------------------

/**
 * The root row's id, or "" when the tree has not landed.
 *
 * Found rather than hardcoded: the root is the one row that parents itself,
 * which is exactly the invariant the server maintains.
 */
export function rootId(tree: PlaneTree): string {
	for (const id in tree) {
		if (tree[id].parent === id) return id;
	}
	return "";
}

/** A row's children as rows, skipping ids the tree does not hold. */
export function childrenOf(tree: PlaneTree, id: string): TreeRow[] {
	const row = tree[id];
	if (!row) return [];
	const out: TreeRow[] = [];
	for (const kid of row.children) {
		const r = tree[kid];
		if (r) out.push(r);
	}
	return out;
}

/**
 * Every ancestor of a row, root first, the row itself excluded.
 *
 * Bounded by the number of rows: a cycle in `parent` would otherwise spin here,
 * and the browser is not the place to trust the server's invariants.
 */
export function ancestorsOf(tree: PlaneTree, id: string): TreeRow[] {
	const out: TreeRow[] = [];
	const seen = new Set<string>([id]);
	let at = tree[id]?.parent ?? "";
	while (at && tree[at] && !seen.has(at)) {
		seen.add(at);
		out.push(tree[at]);
		at = tree[at].parent;
	}
	return out.reverse();
}

/** Whether a row is dot-named: hidden in the sidebar unless the device shows them. */
export function isDotted(row: TreeRow): boolean {
	return row.hidden;
}

/**
 * The tree as the sidebar draws it with dot-named planes hidden: each one
 * left out of its parent's children, so it and everything under it drop out
 * of the walk. The rows stay in the map: a lookup by id (a title, a tray
 * item) still finds them. The same tree when none is dot-named.
 */
export function withoutDotted(tree: PlaneTree): PlaneTree {
	let out: PlaneTree | null = null;
	for (const id in tree) {
		const row = tree[id];
		const kids = row.children.filter((kid) => !tree[kid] || !isDotted(tree[kid]));
		if (kids.length === row.children.length) continue;
		out ??= { ...tree };
		out[id] = { ...row, children: kids };
	}
	return out ?? tree;
}

// -- Coercion ----------------------------------------------------------------

export function coerceStrs(raw: unknown): string[] {
	return Array.isArray(raw) ? raw.map((s) => String(s)) : [];
}

export function coerceTree(raw: unknown): PlaneTree {
	if (!Array.isArray(raw)) return {};
	const out: PlaneTree = {};
	for (const p of raw) {
		if (!p || typeof p !== "object") continue;
		const r = p as Record<string, unknown>;
		const id = String(r.id ?? "");
		if (!id) continue;
		// A row whose kind this build does not know is dropped: there is no
		// rule for what it looks like.
		const kind = String(r.kind ?? KIND_PLANE);
		if (!KINDS.includes(kind)) continue;
		const name = typeof r.name === "string" ? r.name : String(r.title ?? "");
		out[id] = {
			id,
			kind: kind as RowKind,
			title: String(r.title ?? ""),
			name,
			hidden: typeof r.hidden === "boolean" ? r.hidden : name.startsWith("."),
			parent: String(r.parent ?? id),
			children: coerceStrs(r.children),
			spec: String(r.spec ?? ""),
			icon: typeof r.icon === "string" ? r.icon : "",
			system: r.system === true,
		};
	}
	return out;
}

/** What the sidebar node keeps of the wire: rows without children, each branch's ids. */
export type Branches = {
	rows: PlaneTree;
	/** A parent's children in order, by the parent's id (`ROOT_ID` for the top level). */
	branches: Record<string, string[]>;
};

export const EMPTY_BRANCHES: Branches = { rows: {}, branches: {} };

/**
 * One `set_branch` folded into what is kept. Its rows are upserted; each id
 * that left the branch drops its row, unless the row was shipped since under
 * another parent (a transfer whose new branch landed first).
 */
export function foldBranch(kept: Branches, parent: string, ids: string[], raw: unknown): Branches {
	const rows: PlaneTree = { ...kept.rows, ...coerceTree(raw) };
	const left = (kept.branches[parent] ?? []).filter((id) => !ids.includes(id));
	for (const id of left) if (rows[id]?.parent === parent) delete rows[id];
	return { rows, branches: { ...kept.branches, [parent]: ids } };
}

/** The flat tree the sidebar walks: each row with its branch's children, the space row on top. */
export function joinBranches(kept: Branches, before: PlaneTree = EMPTY_TREE): PlaneTree {
	const out: PlaneTree = {};
	const top = kept.branches[ROOT_ID];
	const joined: TreeRow[] = Object.values(kept.rows);
	if (top) {
		joined.push({
			id: ROOT_ID,
			kind: KIND_SPACE,
			title: "",
			name: "",
			hidden: false,
			parent: ROOT_ID,
			children: [],
			spec: "",
			icon: "",
			system: false,
		});
	}
	for (const row of joined) {
		const children = kept.branches[row.id] ?? [];
		const was = before[row.id];
		const same =
			was &&
			was.title === row.title &&
			was.parent === row.parent &&
			was.icon === row.icon &&
			was.spec === row.spec &&
			was.system === row.system &&
			was.hidden === row.hidden &&
			was.kind === row.kind &&
			was.children.length === children.length &&
			was.children.every((c, i) => c === children[i]);
		out[row.id] = same ? was : { ...row, children };
	}
	return out;
}

/** The spec a bare new plane is made from: nuverse's empty plane, first in the Add plane popup. */
export const EMPTY_SPEC = "nuverse.empty";

/**
 * Whether a registered Plane is dot-named: its name past the package
 * (`<package>.<name>`) starts with `.`, as `nuverse..supervisor` does. A
 * service plane's spec, hidden from the plane creation box.
 */
export function isDottedSpec(name: string): boolean {
	const dot = name.indexOf(".");
	return (dot > 0 ? name.slice(dot + 1) : name).startsWith(".");
}

/**
 * The wire's registered Planes, the ones a user may make: dot-named specs
 * dropped. What the Add plane popup and the Specs section offer.
 */
export function coerceRegistered(raw: unknown): Registered[] {
	if (!Array.isArray(raw)) return [];
	const out: Registered[] = [];
	for (const e of raw) {
		if (!e || typeof e !== "object") continue;
		const r = e as Record<string, unknown>;
		const name = String(r.name ?? "");
		if (!name || isDottedSpec(name)) continue;
		out.push({
			name,
			label: String(r.label ?? name),
			group: String(r.group ?? ""),
			icon: String(r.icon ?? ""),
			description: String(r.description ?? ""),
			tags: Array.isArray(r.tags) ? r.tags.map(String) : [],
		});
	}
	return out;
}
