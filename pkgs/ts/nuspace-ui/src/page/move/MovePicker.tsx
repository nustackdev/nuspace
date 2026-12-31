// The "Move to page" picker: all Pages of the space that the Block can go to,
// searchable by name, path and id. A pick puts the Block into that one, last,
// as a drop on its row in the sidebar does. The Block goes once its Page hears
// of it.
//
// A softstone `CommandPalette`, with the rows and the keys of the menus of Recipes
// (../../design/menu.ts). They are asked for as it opens (../../core/pages.ts), and a row at the end asks for
// more.

import {
	CommandEmpty,
	CommandGroup,
	CommandInput,
	CommandItem,
	CommandList,
	CommandPalette,
	Spinner,
} from "@softstone/ui";
import { useRef, useState } from "react";
import { usePages } from "../../core/pages";
import { menuRow, menuRowAside, menuRowTitle } from "../../design";
import { CellIcon } from "../../icon/CellIcon";
import { Lit } from "../../menu/Lit";
import { MenuKeys } from "../../menu/MenuKeys";
import { ranked } from "../../menu/rank";

export function MovePicker({
	block,
	onPick,
	onClose,
}: {
	/** The Block that is to move, null while the picker is shut. */
	block: string | null;
	onPick: (into: string) => void;
	/** It was put away, `picked` or not. */
	onClose: (picked: boolean) => void;
}) {
	const [query, setQuery] = useState("");
	const picked = useRef(false);
	const { pages, more } = usePages(block);
	const others = (pages ?? []).map((p) => ({ id: p.id, title: p.name, about: p.path, look: p }));
	const rows = ranked(query, others);

	const close = () => {
		setQuery("");
		onClose(picked.current);
		picked.current = false;
	};

	return (
		<CommandPalette
			open={block !== null}
			onOpenChange={(next) => {
				if (!next) close();
			}}
			label="Move to page"
			// The keyboard goes where the close sends it, not back to the grip.
			onCloseAutoFocus={(e) => e.preventDefault()}
			// Ranked here (../../menu/rank.ts), as those are.
			shouldFilter={false}
			loop
		>
			<CommandInput placeholder="Move to page" value={query} onValueChange={setQuery} />
			<CommandList className="max-h-[26rem]">
				<CommandEmpty>
					{pages === null ? (
						<Spinner size="sm" tone="neutral" label="Loading pages" className="mx-auto" />
					) : others.length ? (
						`Nothing matches “${query.trim()}”`
					) : (
						"No other page to move to"
					)}
				</CommandEmpty>
				<CommandGroup>
					{rows.map(({ id, title, about, look }) => (
						<CommandItem
							key={id}
							value={id}
							onSelect={() => {
								picked.current = true;
								onPick(id);
								close();
							}}
							className={menuRow}
						>
							<CellIcon id={id} look={look} size="sm" />
							<span className={menuRowTitle}>
								<Lit text={title} query={query} />
							</span>
							<span className={menuRowAside}>{about}</span>
						</CommandItem>
					))}
					{more ? (
						<CommandItem
							value={"\0more"}
							onSelect={more}
							className={menuRow}
							// The caret stays where one searches.
							onMouseDown={(e) => e.preventDefault()}
						>
							More pages
						</CommandItem>
					) : null}
				</CommandGroup>
			</CommandList>
			{rows.length === 0 ? null : <MenuKeys action="Move" />}
		</CommandPalette>
	);
}
