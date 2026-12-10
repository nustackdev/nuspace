// The header across a pane's top: the plane's trail on the left, its
// actions on the right: the plane menu, and close where the pane has one (in
// the menu too). The actions show on hover and on the focused pane.
//
// The trail is the planes above this one, then its own name, each crumb led
// by its plane's icon. A parent is a link to its plane, so the shell's
// anchor rule opens it in this pane: in place on a desk item (written as its
// recent), a plain move on a solo plane. Past two parents the middle folds
// into `...`: the top plane, the parent, the plane.
//
// The plane's own crumb is where it is named: no title sits over its cells.
// A click on its name or its icon opens the plane's menu
// (../menu/PlaneMenuItems.tsx) under the crumb, the same one the `...` opens,
// and a right-click anywhere on the header opens it too (./PaneMenu.tsx).
// Renaming and a new icon are that menu's, in the plane dialog.
//
// Outside the body's scroll, so it stays put while the plane moves under it.
// It is the pane's drag handle (`data-pane-header`) and drags as the pane's
// row in the sidebar would: the pane in a strip, the item for a plane item,
// the plane with its params on a solo plane (../desk/drag.ts). It drags from
// anywhere but its controls' own presses. The drag chip takes a hidden copy
// of the plane's icon.

import {
	Breadcrumb,
	BreadcrumbEllipsis,
	BreadcrumbItem,
	BreadcrumbLink,
	BreadcrumbList,
	BreadcrumbSeparator,
	IconButton,
	OverflowTooltip,
} from "@nustackdev/ui-kit";
import { Ellipsis, X } from "lucide-react";
import { Fragment, useState } from "react";
import { hrefFor } from "../core/router";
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
	paneHeaderIcon,
	paneHeaderName,
	paneHeaderTitle,
} from "../design";
import { headerDragProps, type PaneAt } from "../desk/drag";
import { NodeIcon } from "../icon/NodeIcon";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { Crumb } from "../plane/types";
import { PLANE_MENU, PlaneContextMenu, PlaneDropdown } from "./PaneMenu";

/** The parents a header shows: all of them up to two, else the top one, a fold, the nearest. */
export function crumbsOf(trail: readonly Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : [...trail];
}

const SOLO: PaneAt = { kind: "solo" };

export function PaneHeader({
	at = SOLO,
	planeId,
	title,
	icon,
	trail = [],
	onClose,
	focused = false,
	menu,
}: {
	/** Where the pane sits: what the header drags as. */
	at?: PaneAt;
	planeId: string;
	title: string;
	/** The plane's stored icon, its gricon while it has none. */
	icon?: unknown;
	/** The planes above this one, top first, each with a title to show. */
	trail?: readonly Crumb[];
	/** Close the pane: the header's X. Left out on a solo plane: no close then. */
	onClose?: () => void;
	focused?: boolean;
	/** The plane's menu, as the pane built it (./Pane.tsx). */
	menu: PlaneMenuProps;
}) {
	// The crumb's menu, opened by the name (its trigger) or the icon beside it.
	const [crumbMenu, setCrumbMenu] = useState(false);
	return (
		<PlaneContextMenu menu={menu}>
			<header className={paneHeader} data-pane-header={planeId} {...headerDragProps(at, planeId)}>
				<span data-drag-icon hidden>
					<NodeIcon icon={icon} id={planeId} />
				</span>
				<Breadcrumb className={paneCrumbs}>
					<BreadcrumbList className={paneCrumbList}>
						{crumbsOf(trail).map((c, i) => (
							<Fragment key={c === "fold" ? `fold:${i}` : c.id}>
								<BreadcrumbItem
									className={paneCrumbParent}
									icon={c === "fold" ? undefined : <NodeIcon icon={c.icon} id={c.id} size="md" />}
								>
									{c === "fold" ? (
										<BreadcrumbEllipsis />
									) : (
										<OverflowTooltip label={c.title} side="bottom">
											{/* Not draggable: a drag on the header moves the pane, not the link. */}
											<BreadcrumbLink
												className={paneCrumbLink}
												href={hrefFor(c.id)}
												draggable={false}
											>
												{c.title}
											</BreadcrumbLink>
										</OverflowTooltip>
									)}
								</BreadcrumbItem>
								<BreadcrumbSeparator className={paneCrumbSep} />
							</Fragment>
						))}
						<BreadcrumbItem
							className={paneCrumbHere}
							icon={
								// The name is the menu's trigger, for the keyboard and a reader; the icon is a second way in for the pointer.
								<IconButton
									variant="ghost"
									size="xs"
									tabIndex={-1}
									aria-label={`${title} menu`}
									className={paneHeaderIcon}
									draggable={false}
									onClick={() => setCrumbMenu(true)}
								>
									<NodeIcon icon={icon} id={planeId} size="md" />
								</IconButton>
							}
						>
							<PlaneDropdown menu={menu} align="start" open={crumbMenu} onOpenChange={setCrumbMenu}>
								<button
									type="button"
									aria-current="page"
									className={paneHeaderName}
									draggable={false}
								>
									<OverflowTooltip label={title} side="right">
										<span data-drag-title className={paneHeaderTitle(focused)}>
											{title}
										</span>
									</OverflowTooltip>
								</button>
							</PlaneDropdown>
						</BreadcrumbItem>
					</BreadcrumbList>
				</Breadcrumb>
				<div className={paneHeaderActions}>
					<PlaneDropdown menu={menu}>
						<IconButton variant="ghost" size="sm" aria-label={PLANE_MENU} className={chromeButton}>
							<Ellipsis />
						</IconButton>
					</PlaneDropdown>
					{onClose ? (
						<IconButton
							variant="ghost"
							size="sm"
							aria-label={`Close ${title}`}
							onClick={onClose}
							className={chromeButton}
						>
							<X />
						</IconButton>
					) : null}
				</div>
			</header>
		</PlaneContextMenu>
	);
}
