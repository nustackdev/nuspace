// What a menu of Recipes draws: the inside of one row, and the key hints along
// its bottom. The row element itself is the menu's (a cmdk item in the Add
// page popup, a button in the `/` menu); it wears `menuItem`.

import { Shortcut } from "@nustackdev/ui-kit";
import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import type { Recipe } from "../core/wire";
import {
	menuDescription,
	menuEnter,
	menuFooter,
	menuHit,
	menuKey,
	menuLabel,
	menuPackageChevron,
	menuPackageCount,
	menuText,
	menuTile,
} from "../design";
import { RecipeIcon } from "../icon/RecipeIcon";
import { menuMatch } from "./rank";

/** One row's inside: its icon in a tile, the title lit where `query` hit, what it is about under it, wrapped whole. */
export function RecipeEntry({ recipe, query }: { recipe: Recipe; query: string }) {
	const { id, icon, title, about } = recipe;
	return (
		<MenuEntry
			icon={<RecipeIcon icon={icon} recipe={id} />}
			title={title}
			about={about}
			query={query}
		/>
	);
}

/** The same of anything else that a menu lists. */
export function MenuEntry({
	icon,
	title,
	about,
	query,
}: {
	icon?: ReactNode;
	title: string;
	about: string;
	query: string;
}) {
	return (
		<>
			{icon ? <span className={menuTile}>{icon}</span> : null}
			<span className={menuText}>
				<Title title={title} query={query} />
				{about ? <span className={menuDescription}>{about}</span> : null}
			</span>
			<Shortcut keys={["enter"]} className={menuEnter} />
		</>
	);
}

/** A package's title inside: the chevron saying open or folded, its name, its count. */
export function PackageEntry({
	name,
	count,
	open,
}: {
	name: string;
	count: number;
	open: boolean;
}) {
	return (
		<>
			<ChevronRight className={menuPackageChevron(open)} />
			<span className="truncate">{name}</span>
			<span className={menuPackageCount}>{count}</span>
		</>
	);
}

/** The title, the part the query matched lit. */
function Title({ title, query }: { title: string; query: string }) {
	const hit = menuMatch(query, title);
	if (!hit) return <span className={menuLabel}>{title}</span>;
	const [from, to] = hit;
	return (
		<span className={menuLabel}>
			{title.slice(0, from)}
			<mark className={menuHit}>{title.slice(from, to)}</mark>
			{title.slice(to)}
		</span>
	);
}

/** The keys along the bottom: move, `action` on Enter, close. */
export function MenuKeys({ action }: { action: string }) {
	return (
		<div className={menuFooter}>
			<span className={menuKey}>
				<Shortcut keys={["up"]} size="sm" />
				<Shortcut keys={["down"]} size="sm" />
				Navigate
			</span>
			<span className={menuKey}>
				<Shortcut keys={["enter"]} size="sm" />
				{action}
			</span>
			<span className={menuKey}>
				<Shortcut keys={["esc"]} size="sm" />
				Close
			</span>
		</div>
	);
}
