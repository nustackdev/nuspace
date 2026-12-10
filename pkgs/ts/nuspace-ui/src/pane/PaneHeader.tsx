// The header across a pane's top: the plane's trail on the left, its
// actions on the right: the pane menu, and close where the pane has one (in
// the menu too). The actions show on hover and on the focused pane.
//
// The trail is the planes above this one, then its own name, each crumb led
// by its plane's icon. A parent is a link to its plane, so the shell's
// anchor rule opens it in this pane: in place on a desk item (written as its
// recent), a plain move on a solo plane. Past two parents the middle folds
// into `...`: the top plane, the parent, the plane.
//
// The plane's own crumb is where it is named: no title sits over its cells.
// Where the plane takes it (`onRename`, `onIcon`: the web viewer's planes) a
// click on the name renames it in place (./HeaderName.tsx) and a click on
// the icon opens the icon picker (./HeaderIcon.tsx). Elsewhere both are
// plain.
//
// Outside the body's scroll, so it stays put while the plane moves under it.
// It is the pane's drag handle (`data-pane-header`) and drags as the pane's
// row in the sidebar would: the pane in a strip, the item for a plane item,
// the plane with its params on a solo plane (../desk/drag.ts). It drags from
// anywhere but its controls' own presses, and not at all while the name is
// being edited, so selecting the typed text never moves the pane. The drag
// chip takes a hidden copy of the plane's icon.
//
// Where it sits (`at`) also says whether its menu can move it into the
// tray (../tray/open.ts `paneTrayer`).

import type { Path } from "@nustackdev/ui-core";
import {
	Breadcrumb,
	BreadcrumbEllipsis,
	BreadcrumbItem,
	BreadcrumbLink,
	BreadcrumbList,
	BreadcrumbPage,
	BreadcrumbSeparator,
	IconButton,
	OverflowTooltip,
} from "@nustackdev/ui-kit";
import { X } from "lucide-react";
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
	paneHeaderTitle,
} from "../design";
import { headerDragProps, type PaneAt } from "../desk/drag";
import { NodeIcon } from "../icon/NodeIcon";
import type { Crumb, PlaneMeta } from "../plane/types";
import { paneTrayAgain, paneTrayer } from "../tray/open";
import { HeaderIcon } from "./HeaderIcon";
import { HeaderName } from "./HeaderName";
import { PaneMenu } from "./PaneMenu";

/** The parents a header shows: all of them up to two, else the top one, a fold, the nearest. */
export function crumbsOf(trail: readonly Crumb[]): (Crumb | "fold")[] {
	return trail.length > 2 ? [trail[0], "fold", trail[trail.length - 1]] : [...trail];
}

const SOLO: PaneAt = { kind: "solo" };

export function PaneHeader({
	at = SOLO,
	planeId,
	title,
	trail = [],
	meta,
	onMeta,
	onDelete,
	onRestart,
	onClose,
	focused = false,
	panePath,
	onAskInfo,
	name = title,
	onRename,
	onIcon,
	naming = false,
	onNaming,
	onEnter,
}: {
	/** Where the pane sits: what the header drags as, and whether the menu has the column group. */
	at?: PaneAt;
	planeId: string;
	title: string;
	/** The planes above this one, top first, each with a title to show. */
	trail?: readonly Crumb[];
	/** Null while the plane is loading. */
	meta: PlaneMeta | null;
	onMeta: (patch: Record<string, unknown>) => void;
	/** Left out for a Plane that cannot be deleted. */
	onDelete?: () => void;
	/** Run the plane again. Left out for an absent pane: nothing runs there. */
	onRestart?: () => void;
	/** Close the pane. Left out on a solo plane: no close then. */
	onClose?: () => void;
	focused?: boolean;
	/** The pane's node, where its plane's info lands: the menu's facts. */
	panePath?: Path;
	/** Ask for the plane's info, as the menu opens. */
	onAskInfo?: () => void;
	/** What the rename field opens with: the plane's own name, "" while it has none. */
	name?: string;
	/** Rename the plane. Left out where it takes none: the name is plain then. */
	onRename?: (title: string) => void;
	/** Change the plane's icon. Left out where it takes none: the icon is plain then. */
	onIcon?: (icon: string) => void;
	/** Whether the rename field is open. */
	naming?: boolean;
	onNaming?: (on: boolean) => void;
	/** A rename ended on Enter: on into the plane. */
	onEnter?: () => void;
}) {
	const renames = onRename !== undefined && onNaming !== undefined;
	const editing = renames && naming;
	return (
		<header
			className={paneHeader}
			data-pane-header={planeId}
			{...(editing ? {} : headerDragProps(at, planeId))}
		>
			<span data-drag-icon hidden>
				<NodeIcon icon={meta?.icon} id={planeId} />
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
							onIcon ? (
								<HeaderIcon value={meta?.icon} id={planeId} onChange={onIcon} />
							) : (
								<NodeIcon icon={meta?.icon} id={planeId} size="md" />
							)
						}
					>
						{renames ? (
							<HeaderName
								title={title}
								name={name}
								focused={focused}
								naming={naming}
								onNaming={onNaming}
								onRename={onRename}
								onEnter={onEnter}
							/>
						) : (
							<OverflowTooltip label={title} side="right">
								<BreadcrumbPage data-drag-title className={paneHeaderTitle(focused)}>
									{title}
								</BreadcrumbPage>
							</OverflowTooltip>
						)}
					</BreadcrumbItem>
				</BreadcrumbList>
			</Breadcrumb>
			<div className={paneHeaderActions}>
				<PaneMenu
					planeId={planeId}
					meta={meta}
					onChange={onMeta}
					onDelete={onDelete}
					onRestart={onRestart}
					onTray={paneTrayer(at, planeId)}
					onTrayAgain={paneTrayAgain(at, planeId)}
					onClose={onClose}
					panePath={panePath}
					onAskInfo={onAskInfo}
				/>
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
	);
}
