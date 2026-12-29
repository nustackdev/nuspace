// The rail: what the sidebar folds to. One narrow column of icons on the
// window's left edge, which the shell's sidebar panel holds next to the open
// sidebar (../shell/Shell.tsx): the toggle that brings the sidebar back, then
// the Pages at the top. Every icon is a link like the sidebar's rows, and a
// tooltip on the right names it. Selected is the one the open Page is or hangs
// under, so the rail always says where you are.

import { cn, IconButton, ScrollArea, useProps } from "@nustackdev/ui-kit";
import { useSolo } from "../core/solo";
import { pageHref, ROOT, SIDEBAR } from "../core/wire";
import {
	chromeButton,
	sidebarRail,
	sidebarRailBody,
	sidebarRailHead,
	sidebarRailItem,
	sidebarRailScroll,
	sidebarScrollViewport,
} from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { focusSidebarToggle, setSidebarCollapsed } from "./collapse";
import { SidebarToggle } from "./SidebarHeader";
import { branch, lookOf } from "./tree";

export function SidebarRail() {
	const props = useProps(SIDEBAR);
	const { page, trail } = useSolo();
	const top = trail[0]?.id ?? page;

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
					{(branch(props, ROOT) ?? []).map((id) => {
						const look = lookOf(props, id);
						if (!look) return null;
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
								<a href={pageHref(id)} aria-current={id === top ? "page" : undefined}>
									<NodeIcon icon={look.icon} id={id} />
								</a>
							</IconButton>
						);
					})}
				</nav>
			</ScrollArea>
		</aside>
	);
}
