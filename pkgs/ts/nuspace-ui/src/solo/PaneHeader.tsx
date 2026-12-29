// The header across the stage's top: the trail of the Cell on the left, and
// for a Page its menu on the right, also on a right-click anywhere on it.
//
// The trail is the Cells above this one, then its own name, each led by its
// icon. One above is a link to it. Past two of them the middle folds into
// `...`. The Cell's own name is plain text.
//
// Outside the body's scroll, so it stays put while the body moves under it.

import {
	Breadcrumb,
	BreadcrumbEllipsis,
	BreadcrumbItem,
	BreadcrumbLink,
	BreadcrumbList,
	BreadcrumbPage,
	BreadcrumbSeparator,
	DropdownMenu,
	DropdownMenuTrigger,
	IconButton,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { Ellipsis } from "lucide-react";
import { Fragment } from "react";
import type { SoloCell } from "../core/solo";
import { type Crumb, cellHref } from "../core/wire";
import {
	chromeButton,
	paneCrumbHere,
	paneCrumbLink,
	paneCrumbList,
	paneCrumbParent,
	paneCrumbSep,
	paneCrumbs,
	paneHeader,
	paneHeaderActions,
	paneHeaderName,
	paneHeaderTitle,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { PageContextMenu, PageDropdownContent } from "../menu/PageMenu";

/** The ones above to show: all of them up to two, else the top one, a fold, the nearest. */
function crumbsOf(trail: Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : trail;
}

export function PaneHeader({ solo }: { solo: SoloCell }) {
	const { cell, name, trail } = solo;
	const page = solo.kind === "page";
	const header = (
		<header className={paneHeader}>
			<Breadcrumb className={paneCrumbs}>
				<BreadcrumbList className={paneCrumbList}>
					{crumbsOf(trail).map((c) =>
						c === "fold" ? (
							<Fragment key="fold">
								<BreadcrumbItem className={paneCrumbParent}>
									<BreadcrumbEllipsis />
								</BreadcrumbItem>
								<BreadcrumbSeparator className={paneCrumbSep} />
							</Fragment>
						) : (
							<Fragment key={c.id}>
								<BreadcrumbItem
									className={paneCrumbParent}
									icon={<CellIcon look={c} id={c.id} size="md" />}
								>
									<Tooltip overflow>
										<TooltipTrigger asChild>
											<BreadcrumbLink className={paneCrumbLink} href={cellHref(c.id)}>
												{c.name}
											</BreadcrumbLink>
										</TooltipTrigger>
										<TooltipContent side="bottom">{c.name}</TooltipContent>
									</Tooltip>
								</BreadcrumbItem>
								<BreadcrumbSeparator className={paneCrumbSep} />
							</Fragment>
						),
					)}
					<BreadcrumbItem
						className={paneCrumbHere}
						icon={<CellIcon look={solo} id={cell} size="md" />}
					>
						<BreadcrumbPage className={paneHeaderName}>
							<Tooltip overflow>
								<TooltipTrigger asChild>
									<span className={paneHeaderTitle}>{name}</span>
								</TooltipTrigger>
								<TooltipContent side="right">{name}</TooltipContent>
							</Tooltip>
						</BreadcrumbPage>
					</BreadcrumbItem>
				</BreadcrumbList>
			</Breadcrumb>
			{page ? (
				<div className={paneHeaderActions}>
					<DropdownMenu>
						<DropdownMenuTrigger asChild>
							<IconButton variant="ghost" size="sm" aria-label="Page menu" className={chromeButton}>
								<Ellipsis />
							</IconButton>
						</DropdownMenuTrigger>
						<PageDropdownContent page={cell} align="end" />
					</DropdownMenu>
				</div>
			) : null}
		</header>
	);
	return page ? <PageContextMenu page={cell}>{header}</PageContextMenu> : header;
}
