// The header across a Viewer's top: the trail of the Cell on the left, and on
// the right the menu of the Cell, also on a right-click anywhere on it, and
// Close where the Viewer can be closed. Where it can be dragged, all of the
// header is what it is dragged by, and never a link in it.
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
import { Ellipsis, X } from "lucide-react";
import type * as React from "react";
import { Fragment } from "react";
import type { Place } from "../core/place";
import { type Crumb, cellHref } from "../core/wire";
import {
	chromeButton,
	viewerCrumbHere,
	viewerCrumbLink,
	viewerCrumbList,
	viewerCrumbParent,
	viewerCrumbSep,
	viewerCrumbs,
	viewerHeader,
	viewerHeaderActions,
	viewerHeaderName,
	viewerHeaderTitle,
} from "../design";
import { CellIcon } from "../icon/CellIcon";
import { CellContextMenu, CellDropdownContent } from "../menu/CellMenu";

/** The ones above to show: all of them up to two, else the top one, a fold, the nearest. */
function crumbsOf(trail: Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : trail;
}

export function ViewerHeader({
	cell,
	place,
	drag,
	onClose,
}: {
	cell: string;
	place: Place;
	drag?: React.HTMLAttributes<HTMLElement>;
	onClose?: () => void;
}) {
	const { name, trail, missing } = place;
	const page = place.kind === "page";
	// Of one that isn't in the space there is nothing to say.
	if (missing && !onClose) return null;
	const header = (
		<header className={viewerHeader} {...drag}>
			<span data-drag-icon hidden>
				<CellIcon look={place} id={cell} />
			</span>
			<Breadcrumb className={viewerCrumbs}>
				<BreadcrumbList className={viewerCrumbList}>
					{crumbsOf(trail).map((c) =>
						c === "fold" ? (
							<Fragment key="fold">
								<BreadcrumbItem className={viewerCrumbParent}>
									<BreadcrumbEllipsis />
								</BreadcrumbItem>
								<BreadcrumbSeparator className={viewerCrumbSep} />
							</Fragment>
						) : (
							<Fragment key={c.id}>
								<BreadcrumbItem
									className={viewerCrumbParent}
									icon={<CellIcon look={c} id={c.id} size="md" />}
								>
									<Tooltip overflow>
										<TooltipTrigger asChild>
											<BreadcrumbLink
												className={viewerCrumbLink}
												href={cellHref(c.id)}
												draggable={false}
											>
												{c.name}
											</BreadcrumbLink>
										</TooltipTrigger>
										<TooltipContent side="bottom">{c.name}</TooltipContent>
									</Tooltip>
								</BreadcrumbItem>
								<BreadcrumbSeparator className={viewerCrumbSep} />
							</Fragment>
						),
					)}
					<BreadcrumbItem
						className={viewerCrumbHere}
						icon={<CellIcon look={place} id={cell} size="md" />}
					>
						<BreadcrumbPage className={viewerHeaderName}>
							<Tooltip overflow>
								<TooltipTrigger asChild>
									<span data-drag-title className={viewerHeaderTitle}>
										{name}
									</span>
								</TooltipTrigger>
								<TooltipContent side="right">{name}</TooltipContent>
							</Tooltip>
						</BreadcrumbPage>
					</BreadcrumbItem>
				</BreadcrumbList>
			</Breadcrumb>
			<div data-viewer-actions="" className={viewerHeaderActions}>
				{missing ? null : (
					<DropdownMenu>
						<DropdownMenuTrigger asChild>
							<IconButton variant="ghost" size="sm" aria-label="Menu" className={chromeButton}>
								<Ellipsis />
							</IconButton>
						</DropdownMenuTrigger>
						<CellDropdownContent cell={cell} page={page} inViewer align="end" />
					</DropdownMenu>
				)}
				{onClose ? (
					<IconButton
						variant="ghost"
						size="sm"
						aria-label="Close"
						className={chromeButton}
						onClick={onClose}
					>
						<X />
					</IconButton>
				) : null}
			</div>
		</header>
	);
	if (missing) return header;
	return (
		<CellContextMenu cell={cell} page={page} inViewer>
			{header}
		</CellContextMenu>
	);
}
