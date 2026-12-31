// What a menu of Recipes lists, and in what order: `/` over a Page and the Add
// page window alike. Pure: a menu draws what `menuList` returns and steps its
// keys through `rows`.
//
// Nothing typed: every Recipe, under the package it ships in, nuspace first.
// Typed: one flat list, best match first. Typed with a dot: ids, so back under
// the packages (`nuspace.` is all of nuspace, `show.ka` is Kanban).
//
// A group narrows all of that. When what is typed has nothing in the group, the
// matches outside of it show instead, under a title that says so.

import type { Recipe } from "../core/wire";

/** What a menu ranks by. */
export type Ranked = Pick<Recipe, "id" | "title" | "about"> & { group?: string };

/** The package a Recipe ships in: its id before the first dot. */
const packageOf = (id: string) => id.split(".", 1)[0];
const nameOf = (id: string) => id.slice(id.indexOf(".") + 1);
const clean = (query: string) => query.trim().toLowerCase();

/** Where the query hit. The lower, the better. */
const HIT = { start: 0, word: 1, title: 2, name: 3, group: 4, about: 5, package: 6 };

/** Where `q` hit. Null: it missed. */
function hit(q: string, { id, title, about, group = "" }: Ranked): number | null {
	const t = title.toLowerCase();
	if (t.startsWith(q)) return HIT.start;
	if (t.split(/\s+/).some((w) => w.startsWith(q))) return HIT.word;
	if (t.includes(q)) return HIT.title;
	if (nameOf(id).toLowerCase().includes(q)) return HIT.name;
	if (group.toLowerCase().startsWith(q)) return HIT.group;
	// Only the start of a word: inside one, prose is noise.
	const words = about.toLowerCase().split(/[^a-z0-9]+/);
	if (words.some((w) => w.startsWith(q))) return HIT.about;
	return packageOf(id).startsWith(q) ? HIT.package : null;
}

/** The same in a menu of Recipes, where a dot asks for ids. */
function hitRecipe(q: string, recipe: Recipe): number | null {
	const dot = q.indexOf(".");
	if (dot === -1) return hit(q, recipe);
	if (!packageOf(recipe.id).startsWith(q.slice(0, dot))) return null;
	const rest = q.slice(dot + 1);
	const name = nameOf(recipe.id).toLowerCase();
	return name.startsWith(rest) ? HIT.start : name.includes(rest) ? HIT.title : null;
}

/** Those that `score` finds, best first. Sorting is stable, so a tie keeps their order. */
function best<T>(items: T[], score: (item: T) => number | null): T[] {
	return items
		.map((item) => ({ item, at: score(item) }))
		.filter((r): r is { item: T; at: number } => r.at !== null)
		.sort((a, b) => a.at - b.at)
		.map((r) => r.item);
}

/** Those of `items` that `query` finds, best first, all of them for none. */
export function ranked<T extends Ranked>(query: string, items: T[]): T[] {
	return best(items, (item) => hit(clean(query), item));
}

/** Where `query` sits in `text`, to light it: a word's start first, else the first hit. */
export function menuMatch(query: string, text: string): [number, number] | null {
	const q = clean(query);
	if (!q) return null;
	const t = text.toLowerCase();
	const word = t.search(new RegExp(`(^|\\s)${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`));
	const at = word === -1 ? t.indexOf(q) : t.startsWith(q) ? 0 : word + 1;
	return at === -1 ? null : [at, at + q.length];
}

export type MenuRow = {
	recipe: Recipe;
	/** What its title doesn't say, at its end: "" for nothing. */
	aside: string;
	/** Whether that is the name, which the query hit. */
	named: boolean;
};

export type MenuSection = { title: string; rows: MenuRow[] };

/** The name when only that matched, else the package when no title over the row says it. */
function row(recipe: Recipe, lit: string, titled: boolean): MenuRow {
	const { id, title } = recipe;
	const inName = nameOf(id).toLowerCase().includes(lit);
	const named = lit !== "" && inName && !title.toLowerCase().includes(lit);
	const aside = named ? (titled ? nameOf(id) : id) : titled ? "" : packageOf(id);
	return { recipe, aside, named };
}

/** The package whose Recipes come first. */
const FIRST = "nuspace";

/** The Recipes of each package, as it lists them: nuspace first, then the packages as they came. */
export function byPackage(recipes: Recipe[]): Map<string, Recipe[]> {
	const names = new Set(recipes.map((r) => packageOf(r.id)));
	const order = [...names].sort((a, b) => Number(b === FIRST) - Number(a === FIRST));
	return new Map(order.map((name) => [name, recipes.filter((r) => packageOf(r.id) === name)]));
}

/** In the order of the menu with nothing typed. */
const inOrder = (recipes: Recipe[]) => [...byPackage(recipes).values()].flat();

/** What a menu shows for `query` in `group`, null for all: its sections, and their rows as the keys step them. */
export function menuList(query: string, group: string | null, recipes: Recipe[]) {
	const q = clean(query);
	/** The part that is in a title or a name: past the dot, when there is one. */
	const lit = q.slice(q.indexOf(".") + 1);
	const all = inOrder(recipes);
	const find = (from: Recipe[]) => best(from, (r) => hitRecipe(q, r));
	const flat = (title: string, found: Recipe[]): MenuSection[] =>
		found.length ? [{ title, rows: found.map((r) => row(r, lit, false)) }] : [];

	const matches = find(group === null ? all : all.filter((r) => r.group === group));
	let sections: MenuSection[];
	if (group !== null && matches.length === 0) sections = flat(`Not in ${group}`, find(all));
	else if (q && !q.includes(".")) sections = flat("", matches);
	else {
		// One package has nothing to tell apart.
		const titled = new Set(recipes.map((r) => packageOf(r.id))).size > 1;
		sections = [...byPackage(matches)].map(([name, rs]) => ({
			title: titled ? name : "",
			rows: rs.map((r) => row(r, lit, true)),
		}));
	}
	return { sections, rows: sections.flatMap((s) => s.rows.map((r) => r.recipe)), lit };
}

/** The groups to narrow by, in the order the list has them, and whether `query` finds any in each. */
export function menuGroups(query: string, recipes: Recipe[]): { group: string; any: boolean }[] {
	const any = new Map<string, boolean>();
	for (const r of inOrder(recipes))
		if (r.group) any.set(r.group, any.get(r.group) || hitRecipe(clean(query), r) !== null);
	return [...any].map(([group, any]) => ({ group, any }));
}

/** What a menu holds before anything is typed: the height of its panel comes from it. */
export function menuSize(recipes: Recipe[]) {
	const { sections, rows } = menuList("", null, recipes);
	return {
		rows: rows.length,
		titles: sections.filter((s) => s.title).length,
		groups: recipes.some((r) => r.group),
	};
}
