// What a menu of Recipes does: what is typed, the group, the lit row, and what
// a key does to them. The state is the caller's: the Page's editor has that of
// `/`, the Add page window its own. The field is the caller's too, and forwards
// its keys here. The menu itself only draws (./Menu.tsx).

import { type KeyboardEvent, useId, useMemo, useRef } from "react";
import type { Recipe } from "../core/wire";
import { MENU_ROW } from "../design";
import { menuGroups, menuList } from "./rank";

export type MenuState = {
	query: string;
	/** The group it is narrowed to, null for all. */
	group: string | null;
	/** The lit row. */
	index: number;
	/** Whether the keys lit it: only then does the list scroll to it. */
	byKey: boolean;
};

/** A menu as it opens. */
export const OPENED: MenuState = { query: "", group: null, index: 0, byKey: true };

export function useMenu(
	recipes: Recipe[],
	state: MenuState,
	set: (next: Partial<MenuState>) => void,
	{ onPick, onClose }: { onPick: (recipe: Recipe) => void; onClose: () => void },
) {
	const { query, group, byKey } = state;
	const id = useId();
	const list = useRef<HTMLDivElement | null>(null);
	const details = useRef<HTMLDivElement | null>(null);
	const { sections, rows, lit } = useMemo(
		() => menuList(query, group, recipes),
		[query, group, recipes],
	);
	const groups = useMemo(() => menuGroups(query, recipes), [query, recipes]);
	const index = Math.min(state.index, Math.max(0, rows.length - 1));

	const step = (next: number) => set({ index: next, byKey: true });
	const type = (next: string) => set({ query: next, index: 0, byKey: true });
	const narrow = (next: string | null) => set({ group: next, index: 0, byKey: true });
	const light = (next: number) => set({ index: next, byKey: false });

	/** The next group with anything in it, round either end. */
	const nextGroup = (d: 1 | -1) => {
		const stops = [null, ...groups.filter((g) => g.any || g.group === group).map((g) => g.group)];
		narrow(stops[(stops.indexOf(group) + d + stops.length) % stops.length]);
	};

	/** Whether the menu took the key. */
	const onKey = (e: KeyboardEvent): boolean => {
		if (e.ctrlKey || e.metaKey || e.altKey || e.nativeEvent.isComposing) return false;
		const n = rows.length;
		const page = Math.max(1, Math.floor((list.current?.clientHeight ?? 0) / MENU_ROW) - 2);
		const d = e.key === "ArrowDown" ? 1 : -1;
		switch (e.key) {
			case "ArrowDown":
			case "ArrowUp":
				// With Shift they scroll the right side, which the caret can't reach.
				if (e.shiftKey) details.current?.scrollBy({ top: d * 48 });
				else if (n) step((index + d + n) % n);
				break;
			case "PageDown":
				if (n) step(Math.min(n - 1, index + page));
				break;
			case "PageUp":
				if (n) step(Math.max(0, index - page));
				break;
			case "Tab":
				// With no groups it is the browser's.
				if (groups.length === 0) return false;
				nextGroup(e.shiftKey ? -1 : 1);
				break;
			case "Enter":
				if (rows[index]) onPick(rows[index]);
				break;
			case "Escape":
				onClose();
				break;
			default:
				return false;
		}
		e.preventDefault();
		return true;
	};

	/** What the field says of the list it drives. */
	const field = {
		role: "combobox",
		"aria-expanded": true,
		"aria-autocomplete": "list",
		"aria-controls": `${id}-list`,
		"aria-activedescendant": rows.length ? `${id}-${index}` : undefined,
		autoComplete: "off",
		spellCheck: false,
	} as const;

	return {
		...{ id, field, list, details },
		...{ query, group, groups, sections, rows, index, byKey, lit },
		...{ type, narrow, light, onKey, onPick },
	};
}

export type MenuModel = ReturnType<typeof useMenu>;
