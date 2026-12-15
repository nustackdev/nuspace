// The header across a slot's top: the plane's trail on the left, its
// actions on the right: the plane menu, and close where the slot has one (in
// the menu too). The actions show on hover and on the focused slot.
//
// The trail is the planes above this one, then its own name, each crumb led
// by its plane's icon. A parent is a link to its plane, so the shell's
// anchor rule opens it in this slot: in place on a desk item (written as its
// recent), a plain move on a solo plane. Past two parents the middle folds
// into `...`: the top plane, the parent, the plane.
//
// The plane's own crumb is where it is named: no title sits over its cells.
// It is plain icon and text, not a control, so it drags with the rest of the
// header. The plane's menu (../menu/PlaneMenuItems.tsx) is the `...`'s, and a
// right-click anywhere on the header opens it too (./SlotMenu.tsx). Renaming
// and a new icon are that menu's, in the plane dialog.
//
// Outside the body's scroll, so it stays put while the plane moves under it.
// It is the slot's drag handle (`data-pane-header`) and drags as the slot's
// row in the sidebar would: the strip's pane in a strip, the item for a plane item,
// the plane with its params on a solo plane (../desk/drag.ts). It drags from
// anywhere but its controls' own presses. The drag chip takes a hidden copy
// of the plane's icon.

import {
	Breadcrumb,
	BreadcrumbEllipsis,
	BreadcrumbItem,
	BreadcrumbLink,
	BreadcrumbList,
	BreadcrumbPage,
	BreadcrumbSeparator,
	IconButton,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
} from "@nustackdev/ui-kit";
import { Ellipsis, X } from "lucide-react";
import { Fragment } from "react";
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
	paneHeaderName,
	paneHeaderTitle,
} from "../design";
import { headerDragProps, type SlotAt } from "../desk/drag";
import { NodeIcon } from "../icon/NodeIcon";
import type { PlaneMenuProps } from "../menu/PlaneMenuItems";
import type { Crumb } from "../plane/base/types";
import { PLANE_MENU, PlaneContextMenu, PlaneDropdown } from "./SlotMenu";

/** The parents a header shows: all of them up to two, else the top one, a fold, the nearest. */
export function crumbsOf(trail: readonly Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : [...trail];
}

const SOLO: SlotAt = { kind: "solo" };

export function SlotHeader({
	at = SOLO,
	planeId,
	title,
	icon,
	trail = [],
	onClose,
	focused = false,
	menu,
}: {
	/** Where the slot sits: what the header drags as. */
	at?: SlotAt;
	planeId: string;
	title: string;
	/** The plane's stored icon, its gricon while it has none. */
	icon?: unknown;
	/** The planes above this one, top first, each with a title to show. */
	trail?: readonly Crumb[];
	/** Close the slot: the header's X. Left out on a solo plane: no close then. */
	onClose?: () => void;
	focused?: boolean;
	/** The plane's menu, as the slot built it (./menu.ts). */
	menu: PlaneMenuProps;
}) {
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
										<Tooltip overflow>
											<TooltipTrigger asChild>
												{/* Not draggable: a drag on the header moves the slot, not the link. */}
												<BreadcrumbLink
													className={paneCrumbLink}
													href={hrefFor(c.id)}
													draggable={false}
												>
													{c.title}
												</BreadcrumbLink>
											</TooltipTrigger>
											<TooltipContent side="bottom">{c.title}</TooltipContent>
										</Tooltip>
									)}
								</BreadcrumbItem>
								<BreadcrumbSeparator className={paneCrumbSep} />
							</Fragment>
						))}
						<BreadcrumbItem
							className={paneCrumbHere}
							icon={<NodeIcon icon={icon} id={planeId} size="md" />}
						>
							<BreadcrumbPage className={paneHeaderName}>
								<Tooltip overflow>
									<TooltipTrigger asChild>
										<span data-drag-title className={paneHeaderTitle(focused)}>
											{title}
										</span>
									</TooltipTrigger>
									<TooltipContent side="right">{title}</TooltipContent>
								</Tooltip>
							</BreadcrumbPage>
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
