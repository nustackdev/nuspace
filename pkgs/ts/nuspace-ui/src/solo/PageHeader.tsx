// The header across the Page's top: its trail on the left, its menu on the
// right, also on a right-click anywhere on it.
//
// The trail is the Pages above this one, then its own name, each led by its
// icon. A parent is a link to its Page. Past two parents the middle folds into
// `...`. The Page's own name is plain text: no title sits over its Blocks.
//
// Outside the body's scroll, so it stays put while the Page moves under it.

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
import type { SoloPage } from "../core/solo";
import { type Crumb, pageHref } from "../core/wire";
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
import { NodeIcon } from "../icon/NodeIcon";
import { PageContextMenu, PageDropdownContent } from "../menu/PageMenu";

/** The parents to show: all of them up to two, else the top one, a fold, the nearest. */
function crumbsOf(trail: Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : trail;
}

export function PageHeader({ solo }: { solo: SoloPage }) {
	const { page, name, icon, trail } = solo;
	return (
		<PageContextMenu page={page}>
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
										icon={<NodeIcon icon={c.icon} id={c.id} size="md" />}
									>
										<Tooltip overflow>
											<TooltipTrigger asChild>
												<BreadcrumbLink className={paneCrumbLink} href={pageHref(c.id)}>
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
							icon={<NodeIcon icon={icon} id={page} size="md" />}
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
				<div className={paneHeaderActions}>
					<DropdownMenu>
						<DropdownMenuTrigger asChild>
							<IconButton variant="ghost" size="sm" aria-label="Page menu" className={chromeButton}>
								<Ellipsis />
							</IconButton>
						</DropdownMenuTrigger>
						<PageDropdownContent page={page} align="end" />
					</DropdownMenu>
				</div>
			</header>
		</PageContextMenu>
	);
}
