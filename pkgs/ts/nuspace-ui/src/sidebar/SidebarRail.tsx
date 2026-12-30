// The rail: what the sidebar folds to. One narrow column of icons on the
// window's left edge, which the shell's sidebar panel holds next to the open
// sidebar (../shell/Shell.tsx): the toggle that brings the sidebar back, the
// desks by their first letter, then the Pages at the top. Not the other Cells there, whose icons alone would say
// nothing. Every icon is a link like the sidebar's rows, and a tooltip on the
// right names it. Selected is the desk that shows, or the Page that the Cell on the
// stage is or hangs under, so the rail always says where you are.

import { useProps } from "@nustackdev/nu-ui";
import { cn, IconButton, ScrollArea } from "@softstone/ui";
import type { ReactNode } from "react";
import { useDeskOrder, useDesks } from "../core/desks";
import { usePlace } from "../core/place";
import { deskHref, useRoute } from "../core/router";
import { CELLS, cellHref, ROOT } from "../core/wire";
import {
	chromeButton,
	sidebarRail,
	sidebarRailBody,
	sidebarRailDivider,
	sidebarRailHead,
	sidebarRailItem,
	sidebarRailMonogram,
	sidebarRailScroll,
	sidebarScrollViewport,
} from "../design";
import { deskLabel } from "../desk/model";
import { CellIcon } from "../icon/CellIcon";
import { focusSidebarToggle, setSidebarCollapsed } from "./collapse";
import { SidebarToggle } from "./SidebarHeader";
import { branch, listed } from "./tree";

export function SidebarRail() {
	const props = useProps(CELLS);
	const route = useRoute();
	const desks = useDesks();
	const order = useDeskOrder();
	const on = route.kind === "item" || route.kind === "desk" ? route.desk : "";
	const cell = route.kind === "solo" ? route.cell : "";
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
				<nav aria-label="Desks and pages" className={sidebarRailBody}>
					{order.map((id) => {
						const desk = desks?.[id];
						if (!desk) return null;
						const name = deskLabel(desk.name);
						return (
							<RailLink key={id} href={deskHref(id)} label={name} selected={id === on}>
								<span aria-hidden="true" className={sidebarRailMonogram}>
									{[...name][0].toUpperCase()}
								</span>
							</RailLink>
						);
					})}
					{order.length ? <hr className={sidebarRailDivider} /> : null}
					{branch(props, ROOT)?.cells.map((id) => {
						const look = listed(props, id);
						if (look?.kind !== "page") return null;
						return (
							<RailLink key={id} href={cellHref(id)} label={look.name} selected={id === top}>
								<CellIcon look={look} id={id} />
							</RailLink>
						);
					})}
				</nav>
			</ScrollArea>
		</aside>
	);
}

function RailLink({
	href,
	label,
	selected,
	children,
}: {
	href: string;
	label: string;
	selected: boolean;
	children: ReactNode;
}) {
	return (
		<IconButton
			asChild
			variant="ghost"
			size="sm"
			ring="inset"
			aria-label={label}
			tip={label}
			tipSide="right"
			className={cn(chromeButton, sidebarRailItem(selected))}
		>
			<a href={href} aria-current={selected ? "page" : undefined}>
				{children}
			</a>
		</IconButton>
	);
}
