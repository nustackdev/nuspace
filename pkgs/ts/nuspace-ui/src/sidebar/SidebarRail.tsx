// The rail: what the sidebar folds to. One narrow column of icons on the
// window's left edge, which the shell's sidebar panel holds next to the open
// sidebar (../shell/Shell.tsx): the toggle that brings the sidebar back, then
// the Pages at the top. Not the other Cells there, whose icons alone would say
// nothing. Every icon is a link like the sidebar's rows, and a tooltip on the
// right names it. Selected is the one the Cell on the stage is or hangs under,
// so the rail always says where you are.

import { cn, IconButton, ScrollArea, useProps } from "@nustackdev/ui-kit";
import { usePlace } from "../core/place";
import { useFocusedCell } from "../core/router";
import { CELLS, cellHref, ROOT } from "../core/wire";
import {
	chromeButton,
	sidebarRail,
	sidebarRailBody,
	sidebarRailHead,
	sidebarRailItem,
	sidebarRailScroll,
	sidebarScrollViewport,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { focusSidebarToggle, setSidebarCollapsed } from "./collapse";
import { SidebarToggle } from "./SidebarHeader";
import { branch, listed } from "./tree";

export function SidebarRail() {
	const props = useProps(CELLS);
	const cell = useFocusedCell();
	const { trail } = usePlace(cell);
	const top = trail[0]?.id ?? cell;

	return (
		<aside aria-label="Sidebar" className={sidebarRail}>
			<div className={sidebarRailHead}>
				<SidebarToggle
					label="Show sidebar"
					onClick={() => {
						setSidebarCollapsed(false);
						focusSidebarToggle();
					}}
				/>
			</div>
			<ScrollArea className={sidebarRailScroll} viewportClassName={sidebarScrollViewport}>
				<nav aria-label="Pages" className={sidebarRailBody}>
					{branch(props, ROOT)?.cells.map((id) => {
						const look = listed(props, id);
						if (look?.kind !== "page") return null;
						return (
							<IconButton
								key={id}
								asChild
								variant="ghost"
								size="sm"
								ring="inset"
								aria-label={look.name}
								tip={look.name}
								tipSide="right"
								className={cn(chromeButton, sidebarRailItem(id === top))}
							>
								<a href={cellHref(id)} aria-current={id === top ? "page" : undefined}>
									<CellIcon look={look} id={id} />
								</a>
							</IconButton>
						);
					})}
				</nav>
			</ScrollArea>
		</aside>
	);
}
