// What a menu of Recipes lists for a query, and in what order: `/` over a Page
// and the Add page popup (../sidebar/AddPage.tsx) alike.
//
// Pure: a menu draws what this returns and steps its keys through the same
// flat list.
//
// With nothing typed, the rows are in the order they came in. With a query
// only the matches stay, best first: the title's start beats a word's start
// beats anywhere in it, then the name, then a word's start in what it is about.
//
// Over the rows, one fold: the package a Recipe ships in, the name before the
// dot of its id. The rows of nuspace sit unfolded on top; every other package
// is a title with how many rows it holds, open only while the lit row is in
// it. The arrows step the rows alone, every package's, folded or not, so
// stepping into a package is what opens it; a title is never a stop. Typing
// opens them all.

import type { Recipe } from "../core/wire";

/** What a menu ranks by. */
export type Ranked = Pick<Recipe, "id" | "title" | "about">;

/** Where the query hit, lower is better. Null: it missed. */
function score(query: string, { id, title, about }: Ranked): number | null {
	const q = query.trim().toLowerCase();
	if (!q) return 0;
	const t = title.toLowerCase();
	if (t.startsWith(q)) return 0;
	if (t.split(/\s+/).some((w) => w.startsWith(q))) return 1;
	if (t.includes(q)) return 2;
	// The name past its package: `nuspace.slider` is found by "slid", not by "nu".
	if (
		id
			.slice(id.lastIndexOf(".") + 1)
			.toLowerCase()
			.includes(q)
	)
		return 3;
	// Only the start of a word: inside one, prose is noise.
	const words = about.toLowerCase().split(/[^a-z0-9]+/);
	return words.some((w) => w.startsWith(q)) ? 4 : null;
}

/** `items` that match, best first, each with where it was hit. Sorting is stable, so a tie keeps their order. */
function scored<T extends Ranked>(query: string, items: T[]): { item: T; at: number }[] {
	return items
		.map((item) => ({ item, at: score(query, item) }))
		.filter((r): r is { item: T; at: number } => r.at !== null)
		.sort((a, b) => a.at - b.at);
}

/** Where `query` sits in `title`, to light it: a word's start first, else the first hit. */
export function menuMatch(query: string, title: string): [number, number] | null {
	const q = query.trim().toLowerCase();
	if (!q) return null;
	const t = title.toLowerCase();
	const word = t.search(new RegExp(`(^|\\s)${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`));
	const at = word === -1 ? t.indexOf(q) : t.startsWith(q) ? 0 : word + 1;
	return at === -1 ? null : [at, at + q.length];
}

/** The package a Recipe ships in: its id before the first dot. */
export const packageOf = (id: string) => id.split(".", 1)[0];

/** The package that never folds: its rows sit on top, with no title. */
const FIRST = "nuspace";

/** One package's fold and its rows. */
export type MenuPackage<T extends Ranked = Recipe> = {
	name: string;
	/** Whether it has a title: not nuspace, nor a list from one package. */
	titled: boolean;
	/** Whether its rows show. A folded package's rows are still the arrows' stops. */
	open: boolean;
	/** At least one. */
	items: T[];
};

/**
 * The menu's packages for `query`, in order: nuspace untitled on top, then the
 * rest, in the order they came in or, with a query, best match first. Only the
 * package holding `lit` (a Recipe's id) is open, until a query opens all.
 */
export function menuPackages<T extends Ranked>(
	query: string,
	items: T[],
	lit = "",
): MenuPackage<T>[] {
	const names = [...new Set(items.map((i) => packageOf(i.id)))];
	const typed = query.trim() !== "";
	return names
		.map((name) => {
			const rows = scored(
				query,
				items.filter((item) => packageOf(item.id) === name),
			);
			const titled = name !== FIRST && names.length > 1;
			const open = !titled || typed || name === packageOf(lit);
			return { name, titled, open, best: rows[0]?.at ?? 0, items: rows.map((r) => r.item) };
		})
		.filter((p) => p.items.length > 0)
		.sort((a, b) => Number(b.name === FIRST) - Number(a.name === FIRST) || a.best - b.best)
		.map(({ best: _, ...p }) => p);
}

/** Those of `items` that `query` finds, best first, all of them for none. */
export function ranked<T extends Ranked>(query: string, items: T[]): T[] {
	return scored(query, items).map((r) => r.item);
}

/** Every row in menu order, folded or not: what the arrows step through. */
export function menuRows<T extends Ranked>(packages: MenuPackage<T>[]): T[] {
	return packages.flatMap((p) => p.items);
}
