// The sidebar: the whole left column. Top to bottom: the header, New page, the
// Pages (an add row while there are none), the footer. The header and footer
// are fixed bars, what is between them scrolls.
//
// The tree is lazy: the server sends the Pages at the top and those in every
// unfolded one, and nothing below a folded one. Selected is the row of the
// Page on the stage. Until the first Pages land, rows stand in for them.
//
// The width and the fold of the column are the shell's split panel it sits in
// (../shell/Shell.tsx). Folded, it stays mounted: the Add page popup lives
// here and is opened from anywhere.

import { ScrollArea, Skeleton, useProps } from "@nustackdev/ui-kit";
import { ChevronsDownUp, FilePlus, Plus } from "lucide-react";
import { useMemo } from "react";
import { useSolo } from "../core/solo";
import { ROOT, SIDEBAR } from "../core/wire";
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
import { NEW_PAGE_KEYS, openAddPage } from "./add";
import { SidebarFocusContext, useSidebarFocus } from "./focus";
import { PagesTree } from "./PagesTree";
import { SidebarFooter } from "./SidebarFooter";
import { SidebarHeader } from "./SidebarHeader";
import { SectionAction, SidebarSection, useSectionFold } from "./SidebarSection";
import { useUnfolded } from "./state";
import { branch, visibleRows } from "./tree";

/** Row keys that are not the id of a Page. */
const NEW_KEY = "+new";
const ADD_KEY = "+add";

export function Sidebar() {
	const props = useProps(SIDEBAR);
	const [unfolded, fold] = useUnfolded();
	const [folded, foldSection] = useSectionFold("pages");
	const { page } = useSolo();
	const loading = branch(props, ROOT) === null;
	const rows = useMemo(() => visibleRows(props, unfolded), [props, unfolded]);

	// Every row of the body, in the order it is drawn: what the arrows walk.
	const keys = useMemo(() => {
		if (loading || folded) return [NEW_KEY];
		return [NEW_KEY, ...(rows.length ? rows.map((r) => r.id) : [ADD_KEY])];
	}, [loading, folded, rows]);
	const focus = useSidebarFocus(keys, keys.includes(page) ? page : null);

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
						aria-label="Pages"
						ref={focus.containerRef}
						className={sidebarBody}
						tabIndex={-1}
						onClick={focus.onClick}
						onKeyDown={focus.onKeyDown}
					>
						<SidebarSection label="New">
							<ActionRow
								rowKey={NEW_KEY}
								label="New page"
								icon={FilePlus}
								keys={NEW_PAGE_KEYS}
								onClick={() => openAddPage()}
							/>
						</SidebarSection>
						{loading ? (
							<SidebarSkeleton />
						) : (
							<SidebarSection
								label="Pages"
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
								{rows.length ? (
									<PagesTree rows={rows} selected={page} fold={fold} />
								) : (
									<ActionRow rowKey={ADD_KEY} label="Add a page" onClick={() => openAddPage()} />
								)}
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

/** Row-shaped placeholders, so the sidebar does not move when the Pages land. */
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
