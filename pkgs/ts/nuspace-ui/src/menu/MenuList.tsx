// The rows of a menu, under the packages they ship in. The keys and the pointer
// light one, a click adds it.

import { ScrollArea } from "@softstone/ui";
import { type PointerEvent, useEffect, useLayoutEffect, useRef } from "react";
import { menuListSide, menuRow, menuRowAside, menuRows, menuRowTitle, menuTitle } from "../design";
import { RecipeIcon } from "../icon/RecipeIcon";
import { Lit } from "./Lit";
import type { MenuModel } from "./useMenu";

/** How long a pointer on its way to the right side has to rest on a row to light it. */
const REST_MS = 120;

export function MenuList({ what, model }: { what: "page" | "block"; model: MenuModel }) {
	const { id, sections, query, group, index, byKey, lit, light, onPick, list } = model;

	// The list follows the keys, never the pointer. The first row brings its title along.
	// biome-ignore lint/correctness/useExhaustiveDependencies: what is typed is a new list
	useLayoutEffect(() => {
		if (!byKey) return;
		const el = list.current;
		if (!el) return;
		if (index === 0) el.scrollTop = 0;
		else el.querySelector('[data-selected="true"]')?.scrollIntoView({ block: "nearest" });
	}, [index, byKey, query, group]);

	// Rows also move under a pointer that rests: a scroll, a new letter. Only one
	// that moved itself lights a row. Heading for the right side it crosses rows
	// too, so then it has to rest on one.
	const last = useRef<{ x: number; y: number } | null>(null);
	const rest = useRef(0);
	useEffect(() => () => clearTimeout(rest.current), []);
	const move = (e: PointerEvent, i: number) => {
		const from = last.current;
		last.current = { x: e.clientX, y: e.clientY };
		if (!from) return;
		const [dx, dy] = [e.clientX - from.x, e.clientY - from.y];
		if (dx === 0 && dy === 0) return;
		clearTimeout(rest.current);
		if (i === index) return;
		if (dx > Math.abs(dy)) rest.current = window.setTimeout(() => light(i), REST_MS);
		else light(i);
	};

	let next = 0;
	return (
		<ScrollArea
			className={menuListSide}
			viewportRef={list}
			viewportClassName="overflow-y-auto!"
			onPointerLeave={() => clearTimeout(rest.current)}
		>
			<div
				id={`${id}-list`}
				role="listbox"
				aria-label={what === "page" ? "Pages to add" : "Blocks to add"}
				className={menuRows(Boolean(sections[0]?.title))}
			>
				{sections.map(({ title, rows }) => (
					// biome-ignore lint/a11y/useSemanticElements: a fieldset is of a form
					<div key={title} role="group" aria-label={title || undefined}>
						{title ? (
							<div aria-hidden="true" className={menuTitle}>
								<span className="truncate">{title}</span>
							</div>
						) : null}
						{rows.map(({ recipe, aside, named }) => {
							const i = next++;
							return (
								// biome-ignore lint/a11y/useKeyWithClickEvents lint/a11y/useFocusableInteractive: the field has the keys
								<div
									key={recipe.id}
									id={`${id}-${i}`}
									role="option"
									aria-selected={i === index}
									aria-describedby={i === index ? `${id}-about` : undefined}
									data-selected={i === index}
									onPointerMove={(e) => move(e, i)}
									onClick={() => onPick(recipe)}
									className={menuRow}
								>
									<RecipeIcon icon={recipe.icon} recipe={recipe.id} size="sm" />
									<span className={menuRowTitle}>
										<Lit text={recipe.title} query={lit} />
									</span>
									{aside ? (
										<span className={menuRowAside}>
											<Lit text={aside} query={named ? lit : ""} />
										</span>
									) : null}
								</div>
							);
						})}
					</div>
				))}
			</div>
		</ScrollArea>
	);
}
