// The sidebar: the whole left column. Top to bottom: the header, New desk and
// New page, a folder for each desk, the tree of the space, the Recipes, the footer. The header and footer are fixed bars, what is
// between them scrolls.
//
// The tree is lazy: the server sends the first Cells at the top and in every
// unfolded one, and nothing below a folded one. Selected is the row of what is
// on the stage: that of a Cell in the tree when it shows by itself, and on a desk
// that of its item or the pane in focus there. Until the first ones land, rows stand in for them.
//
// The width and the fold of the column are the shell's split panel it sits in
// (../shell/Shell.tsx). Folded, it stays mounted: the Add page window lives
// here and is opened from anywhere.

import { useProps } from "@nustackdev/nu-ui";
import { ScrollArea, Skeleton } from "@softstone/ui";
import { ChevronsDownUp, FilePlus, Plus } from "lucide-react";
import { useMemo } from "react";
import { NEW_PAGE_KEYS, openAddPage } from "../core/addPage";
import { useRecipes } from "../core/recipes";
import { useRoute } from "../core/router";
import { CELLS, ROOT } from "../core/wire";
import {
	sidebarAside,
	sidebarBody,
	sidebarIndent,
	sidebarScroll,
	sidebarScrollViewport,
	sidebarSkeletonBar,
	sidebarSkeletonRow,
} from "../design";
import { ActionRow } from "./ActionRow";
import { AddPage } from "./AddPage";
import { CellsTree } from "./CellsTree";
import { DeskFolders, folderKeys, useFolders } from "./DeskFolders";
import { SidebarFocusContext, useSidebarFocus } from "./focus";
import { selectedKey, useFolds } from "./folders";
import { NEW_DESK_KEY, NewDesk } from "./NewDesk";
import { Recipes, recipeRows, useOpenedPackages } from "./Recipes";
import { SidebarFooter } from "./SidebarFooter";
import { SidebarHeader } from "./SidebarHeader";
import { SectionAction, SidebarSection, useSectionFold } from "./SidebarSection";
import { useUnfolded } from "./state";
import { branch, rowKey, treeRows } from "./tree";

/** The key of the row over the tree, which no Cell has as its id. */
const NEW_KEY = "+new";

export function Sidebar() {
	const cells = useProps(CELLS);
	const [unfolded, fold] = useUnfolded();
	const [folded, foldSection] = useSectionFold("pages");
	const recipes = useRecipes("is_page");
	const [recipesFolded, foldRecipes] = useSectionFold("recipes");
	const [opened, openPackage] = useOpenedPackages();
	const route = useRoute();
	const folders = useFolders();
	const folds = useFolds();
	const cell = route.kind === "solo" ? route.cell : "";
	const selected =
		route.kind === "item" ? selectedKey(route.desk, route.item, route.focus, folds) : cell;
	const loading = branch(cells, ROOT) === null;
	const rows = useMemo(() => treeRows(cells, unfolded), [cells, unfolded]);
	const offered = useMemo(() => recipeRows(recipes, opened), [recipes, opened]);

	// Every row of the body, in the order it is drawn: what the arrows walk.
	const keys = useMemo(() => {
		const top = [NEW_DESK_KEY, NEW_KEY];
		if (loading) return top;
		return [
			...top,
			...folderKeys(folders),
			...(folded ? [] : rows.map(rowKey)),
			...(recipesFolded ? [] : offered.map((r) => r.key)),
		];
	}, [loading, folders, folded, rows, recipesFolded, offered]);
	const focus = useSidebarFocus(keys, keys.includes(selected) ? selected : null);

	return (
		<aside aria-label="Sidebar" className={sidebarAside}>
			<SidebarHeader />
			<SidebarFocusContext value={focus}>
				{/* A click in the empty room under the rows focuses the body too, so the arrows work. */}
				<ScrollArea
					className={sidebarScroll}
					viewportClassName={sidebarScrollViewport}
					onClick={(e) => {
						const body = focus.containerRef.current;
						if (body && !body.contains(e.target as Node)) body.focus({ preventScroll: true });
					}}
				>
					{/* The body takes the focus a click leaves, out of the tab order: see ./focus.ts. */}
					<nav
						aria-label="Space"
						ref={focus.containerRef}
						className={sidebarBody}
						tabIndex={-1}
						onClick={focus.onClick}
						onKeyDown={focus.onKeyDown}
					>
						<SidebarSection label="New">
							<NewDesk />
							<ActionRow
								rowKey={NEW_KEY}
								label="New page"
								icon={FilePlus}
								keys={NEW_PAGE_KEYS}
								onClick={() => openAddPage()}
							/>
						</SidebarSection>
						{loading ? null : <DeskFolders folders={folders} cells={cells} selected={selected} />}
						{loading ? (
							<SidebarSkeleton />
						) : (
							<SidebarSection
								label="Space"
								title={{
									folded,
									onFoldedChange: foldSection,
									actions: (
										<>
											<SectionAction label="New page" onClick={() => openAddPage()}>
												<Plus />
											</SectionAction>
											<SectionAction
												label="Collapse all"
												onClick={() => {
													for (const id of unfolded) fold(id, false);
												}}
											>
												<ChevronsDownUp />
											</SectionAction>
										</>
									),
								}}
							>
								<CellsTree cells={cells} rows={rows} selected={cell} fold={fold} />
							</SidebarSection>
						)}
						{loading || offered.length === 0 ? null : (
							<SidebarSection
								label="Recipes"
								title={{ folded: recipesFolded, onFoldedChange: foldRecipes }}
							>
								<Recipes rows={offered} onOpen={openPackage} />
							</SidebarSection>
						)}
					</nav>
				</ScrollArea>
			</SidebarFocusContext>
			<SidebarFooter />
			<AddPage />
		</aside>
	);
}

/** Row-shaped placeholders, so the sidebar does not move when the tree lands. */
function SidebarSkeleton() {
	return (
		<div aria-busy="true">
			{[0, 1, 1].map((depth, i) => (
				<div
					// biome-ignore lint/suspicious/noArrayIndexKey: placeholders have no identity
					key={i}
					className={sidebarSkeletonRow}
					style={sidebarIndent(depth)}
				>
					<Skeleton className={sidebarSkeletonBar} />
				</div>
			))}
		</div>
	);
}
