// The sidebar screen: the phone's way to everything, full screen, slid in
// from the left over the plane. It is the kit's Screen bound to the
// sidebar's history mark (./open.ts): swipe it left, tap the dock's ☰ or go
// back to close it; tap a row and it closes onto what the row opens.
//
// Top to bottom, as on desktop minus the footer: the kit AppBar every screen
// wears ("Planes", no back since a swipe or the dock's ☰ closes it, a + for
// a new plane at the top), then the sections, desktop's:
// a section per desk, Planes, Specs. Desktop's nav rows (home, search,
// settings) are the dock's (../dock/Dock.tsx), static entries in a bar.
// Every group is one section (./Section.tsx), every line one row
// (./Row.tsx): 44px, one icon size, one label edge a depth, every chevron
// and + in one column, titles and rows alike. The data and the ops
// are desktop's: the SidebarRef node's tree and fold state
// (../../sidebar/state.ts), the desks feed and the roles
// (../../core/desks.ts), the desk folds (../../sidebar/folders.ts), the
// sidebar ops (../../sidebar/ops.ts). Only the touch presentation is the
// phone's own.
//
//   a desk    titled with the desk's name, tap the title to fold; a row per
//             item (./model.ts) at depth 0: a plane item opens as itself; a
//             strip, its planes' icons as one composite and their titles on
//             one line (./Strip.tsx), opens the desk pager on its first pane
//   Planes    + in the title's trail; the tree, lazy like desktop's: the
//             chevron at the row's end opens a branch, the rest of the row
//             opens the plane. Long-press a row for its plane menu, the
//             one desktop's tree rows draw (../../menu/PlaneMenuItems.tsx)
//             in a kit ContextMenu, a bottom sheet on the phone
//   Specs     a group per package, tap to open; tap an entry to make a plane
//
// No drag, no keyboard walk, no hover actions: the long-press menu holds
// what desktop's row menus do. Its open rows close the sidebar first, as a
// row's tap does (`leaveThen`); Rename... and Change icon... open the plane
// dialog over the sidebar; Delete asks first (../remove.ts), and deleting
// what the screen shows closes the sidebar first, so the screen leaves for
// home from a plain entry and back never lands on a sidebar over a plane that
// is gone.

import type { Path } from "@nustackdev/ui-core";
import {
	type AnchorRule,
	ContextMenu,
	ContextMenuContent,
	ContextMenuTrigger,
	IconButton,
	pathKey,
	Skeleton,
	useAnchorCatcher,
} from "@nustackdev/ui-kit";
import { AppBar, AppBarAction, Screen, ScreenContent } from "@nustackdev/ui-kit/touch";
import { Package, Plus, RotateCw } from "lucide-react";
import { Fragment, useCallback, useMemo, useRef } from "react";
import { useDeskOrder, useDesks, useRoles } from "../../core/desks";
import { lookOf, type PlaneLook, usePlaneLooks } from "../../core/looks";
import { openRule } from "../../core/open";
import { useTypePath } from "../../core/regions";
import {
	focusedRoute,
	hrefFor,
	itemHref,
	openPane,
	openPlane,
	type Route,
	shapeOfHref,
	useRoute,
} from "../../core/router";
import { notifyOp } from "../../core/wire";
import {
	mobileSidebarBody,
	mobileSidebarList,
	mobileSidebarScreen,
	planeMenu,
	sidebarReloadIcon,
} from "../../design";
import { NodeIcon } from "../../icon/NodeIcon";
import { PlaneMenuItems, type PlaneMenuProps } from "../../menu/PlaneMenuItems";
import { contextTouchParts } from "../../menu/parts";
import { createPlane, openAddPlane } from "../../sidebar/add";
import { deskLabel, folderKey, setFolded, useFolds } from "../../sidebar/folders";
import { rolePlanes } from "../../sidebar/nav";
import type { Notify, Ops } from "../../sidebar/ops";
import { useSpecsReload } from "../../sidebar/reload";
import { canDelete, deletePlane } from "../../sidebar/remove";
import {
	foldBranch,
	groupKey,
	isGroupKey,
	notePage,
	useExpanded,
	useReopenFolds,
	useShownTree,
	useSidebarValue,
} from "../../sidebar/state";
import {
	branchEnds,
	namesOf,
	showsNoPlanes,
	siblingNames,
	subtreeOf,
	visibleRows,
} from "../../sidebar/tree";
import { childrenOf, type PlaneTree, type Registered, ROOT_ID, rootId } from "../../sidebar/types";
import { renameNode, setNodeIcon } from "../../space/ref";
import { useBranchMore } from "../../space/store";
import { confirmPlaneDelete } from "../remove";
import { AddPlaneMenu, addGroups } from "./AddPlaneMenu";
import { type DeskRow, deskPlanes, deskRows } from "./model";
import { leaveThen, SIDEBAR_MARK } from "./open";
import { MobileRow, RowAdd, RowChevron, RowFold } from "./Row";
import { MobileSection } from "./Section";
import { StripIcon, StripLabel } from "./Strip";

/** The attribute a desk's strip row carries: the plane a tap focuses. */
export const PANE_ATTR = "data-pane";

/**
 * A link tapped in the sidebar: closed first, then followed the way the shell
 * follows it (../../core/open.ts `openRule`), a desk's strip rows
 * through `openPane`. Anything not the app's stays the browser's.
 */
export const mobileSidebarRule: AnchorRule = (href, gesture, anchor, event) => {
	const hit = shapeOfHref(href);
	if (!hit) return false;
	// A strip row: the pager on its pane, as desktop's pane row opens it.
	const pane = anchor.closest(`[${PANE_ATTR}]`)?.getAttribute(PANE_ATTR);
	if (pane && hit.shape.kind === "item" && gesture === "plain") {
		const { desk, item } = hit.shape;
		leaveThen(() => openPane(desk, item, pane));
		return true;
	}
	leaveThen(() => openRule(href, gesture, anchor, event));
	return true;
};

/** The sidebar screen, at the SidebarRef node once it lands; placeholders before. */
export function MobileSidebar() {
	const path = useTypePath("SidebarRef");
	// The links inside, caught here.
	const panel = useRef<HTMLDivElement | null>(null);
	useAnchorCatcher(panel, mobileSidebarRule);

	return (
		<Screen mark={SIDEBAR_MARK}>
			<ScreenContent side="left" aria-label="Sidebar" data-sidebar-screen="">
				<div ref={panel} className={mobileSidebarScreen}>
					<AppBar
						title="Planes"
						actions={
							path ? (
								<AppBarAction
									label="Add plane"
									icon={<Plus />}
									data-add-plane=""
									onClick={() => openAddPlane({ parent: ROOT_ID })}
								/>
							) : null
						}
					/>
					{path ? <SidebarBody path={path} /> : <SidebarBooting />}
				</div>
			</ScreenContent>
		</Screen>
	);
}

/** Before the SidebarRef node lands: row-shaped placeholders. */
function SidebarBooting() {
	return (
		<nav aria-label="Planes" className={mobileSidebarBody}>
			<div className={mobileSidebarList}>
				<div aria-busy="true">
					{[0, 1, 2].map((i) => (
						<MobileRow
							key={i}
							icon={<Skeleton className="size-5 rounded-md" />}
							label={<Skeleton className="h-4 w-32" />}
						/>
					))}
				</div>
			</div>
		</nav>
	);
}

function SidebarBody({ path }: { path: Path }) {
	const fed = useSidebarValue(path);
	const { loaded, registered } = fed;
	const tree = useShownTree(fed.tree);
	const expandedList = useExpanded(path);
	const expanded = useMemo(() => new Set(expandedList), [expandedList]);
	const roles = useRoles();
	const route = useRoute();
	const key = pathKey(path);

	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const notify: Notify = useCallback(
		<K extends keyof Ops & string>(op: K, args: Ops[K]) => notifyOp<Ops, K>(path, op, args),
		[key],
	);
	// A new session (this node drawn again after a reconnect) has heard none of the folds.
	useReopenFolds(path, (id) => notify("plane.page", { plane_id: id }));

	// Open or close a branch (a plane, or a specs group); the server hears planes only, as on desktop.
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const setOpen = useCallback(
		(id: string, open: boolean) => {
			foldBranch(path, id, open);
			// A Specs group folds in the browser only: the server keeps plane branches.
			if (!isGroupKey(id)) notify(open ? "plane.expand" : "plane.collapse", { plane_id: id });
		},
		[key, notify],
	);
	const toggle = (id: string) => setOpen(id, !expanded.has(id));
	const expand = useCallback((id: string) => setOpen(id, true), [setOpen]);

	const hidden = useMemo(() => rolePlanes(roles), [roles]);
	const rows = useMemo(
		() => visibleRows(tree, childrenOf(tree, rootId(tree)), expanded, hidden),
		[tree, expanded, hidden],
	);
	const ends = useMemo(() => branchEnds(tree, rows), [tree, rows]);
	// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value.
	const onMore = useCallback(
		(parent: string) => {
			notePage(path, parent);
			notify("plane.page", { plane_id: parent });
		},
		[key, notify],
	);
	const loading = !loaded || !rootId(tree);
	const selected = route.kind === "solo" ? route.plane : "";

	return (
		<nav aria-label="Planes" className={mobileSidebarBody}>
			<div className={mobileSidebarList}>
				{loading ? null : (
					<>
						<DeskSections route={route} />
						<MobileSection
							label="Planes"
							title="Planes"
							trail={<RowAdd label="New plane" onClick={() => openAddPlane({ parent: ROOT_ID })} />}
						>
							{rows.length ? null : (
								<MobileRow
									as="button"
									icon={<Plus />}
									label="Add a plane"
									onClick={() => openAddPlane({ parent: ROOT_ID })}
								/>
							)}
							{rows.map((row) => (
								<Fragment key={row.key}>
									<PlaneRow
										row={row}
										selected={row.id === selected}
										onToggle={() => toggle(row.id)}
										menu={planeMenuOf(tree, row.id)}
									/>
									{/* Every branch that ends here: its "more" line while it holds more. */}
									{ends.get(row.key)?.map(({ parent, depth }) => (
										<BranchMore key={parent} parent={parent} depth={depth} onMore={onMore} />
									))}
								</Fragment>
							))}
						</MobileSection>
						<Specs registered={registered} expanded={expanded} toggle={toggle} notify={notify} />
					</>
				)}
			</div>
			<AddPlaneMenu registered={registered} expand={expand} />
		</nav>
	);
}

// -- Desks ----------------------------------------------------------------------

/** A section per desk, in the desks' order: titled with its name, folding, its items. */
function DeskSections({ route }: { route: Route }) {
	const desks = useDesks();
	const order = useDeskOrder();
	const folds = useFolds();
	const list = useMemo(
		() => order.flatMap((id) => (desks?.[id] ? [{ id, desk: desks[id] }] : [])),
		[desks, order],
	);
	const looks = usePlaneLooks(useMemo(() => deskPlanes(list.map((d) => d.desk)), [list]));

	return list.map(({ id, desk }) => {
		const name = deskLabel(desk.name);
		const rows = deskRows(desk);
		// The item the screen shows.
		const on = route.kind === "item" && route.desk === id ? route.item.id : "";
		return (
			<MobileSection
				key={id}
				label={name}
				title={name}
				head={{ "data-desk": id }}
				folded={folds.has(folderKey(id))}
				onFold={(folded) => setFolded(folderKey(id), folded)}
			>
				{rows.length ? (
					rows.map((r) => (
						<DeskItemRow
							key={r.item.id}
							deskId={id}
							at={r}
							looks={looks}
							selected={r.item.id === on}
						/>
					))
				) : (
					<MobileRow kind="note" label="Empty desk" />
				)}
			</MobileSection>
		);
	});
}

/**
 * One row of a desk section: a desk item, one line like any row. A plane
 * item opens as itself. A strip opens the desk pager on its first pane
 * (`PANE_ATTR`, which `mobileSidebarRule` reads): its planes' icons as one
 * composite in the lead, their titles on the line.
 */
function DeskItemRow({
	deskId,
	at,
	looks,
	selected,
}: {
	deskId: string;
	at: DeskRow;
	looks: Record<string, PlaneLook>;
	selected: boolean;
}) {
	const { item, planes, pane } = at;
	const common = {
		as: "a" as const,
		href: itemHref(deskId, item.id),
		"aria-current": selected ? ("page" as const) : undefined,
		selected,
		"data-item": item.id,
	};
	if (item.kind === "plane") {
		const look = lookOf(looks, planes[0] ?? "");
		return (
			<MobileRow
				{...common}
				icon={<NodeIcon icon={look.icon} id={planes[0] ?? ""} />}
				label={look.title}
			/>
		);
	}
	const shown = planes.map((p) => lookOf(looks, p));
	const titles = shown.map((l) => l.title);
	return (
		<MobileRow
			{...common}
			{...{ [PANE_ATTR]: pane || undefined }}
			aria-label={titles.join(", ")}
			icon={<StripIcon planes={shown.map((l, i) => ({ id: planes[i] ?? "", icon: l.icon }))} />}
			label={<StripLabel titles={titles} />}
		/>
	);
}

// -- Planes ---------------------------------------------------------------------

/**
 * A plane row's menu, desktop's tree row menu (../../sidebar/PlanesTree.tsx)
 * with the phone's ways: no desktop rows, open rows and a delete of what the
 * screen shows closing the sidebar first, and a delete that asks.
 */
function planeMenuOf(tree: PlaneTree, id: string): PlaneMenuProps {
	const row = tree[id];
	const title = row?.title || "Untitled";
	const parent = row?.parent ?? "";
	const remove = () =>
		void confirmPlaneDelete(title).then((yes) => {
			if (!yes) return;
			// On screen (or under it): closed first, so the move home lands on a plain entry.
			if (subtreeOf(tree, id).includes(focusedRoute()))
				leaveThen(() => deletePlane(id, parent, title));
			else deletePlane(id, parent, title);
		});
	return {
		planeId: id,
		place: "sidebar",
		title: row?.title ?? "",
		icon: row?.icon,
		names: namesOf(tree, id),
		info: { parent },
		add: () => openAddPlane({ parent: id }),
		edit: {
			name: row?.title ?? "",
			icon: row?.icon ?? "",
			rename: (next) => renameNode(id, parent, next),
			setIcon: (icon) => setNodeIcon(id, icon),
			taken: siblingNames(tree, id),
		},
		remove: canDelete(tree, id) ? remove : null,
		leave: leaveThen,
	};
}

function PlaneRow({
	row,
	selected,
	onToggle,
	menu,
}: {
	row: ReturnType<typeof visibleRows>[number];
	selected: boolean;
	onToggle: () => void;
	/** Its plane menu, on a long-press. */
	menu: PlaneMenuProps;
}) {
	return (
		<>
			<ContextMenu>
				<ContextMenuTrigger asChild>
					<MobileRow
						data-plane-row={row.id}
						selected={selected}
						depth={row.depth}
						main={{ href: hrefFor(row.id), current: selected }}
						icon={<NodeIcon icon={row.icon} id={row.id} />}
						label={row.title}
						trail={
							<RowFold
								open={row.open}
								label={row.open ? `Close ${row.title}` : `Open ${row.title}`}
								onClick={onToggle}
							/>
						}
					/>
				</ContextMenuTrigger>
				<ContextMenuContent className={planeMenu} aria-label={row.title} data-plane-menu={row.id}>
					<PlaneMenuItems parts={contextTouchParts} {...menu} />
				</ContextMenuContent>
			</ContextMenu>
			{showsNoPlanes(row) ? (
				<MobileRow kind="note" depth={row.depth + 1} label="No planes inside" />
			) : null}
		</>
	);
}

/** A branch's "Show more" line, while its parent holds child planes past what it shows. */
function BranchMore({
	parent,
	depth,
	onMore,
}: {
	parent: string;
	depth: number;
	onMore: (parent: string) => void;
}) {
	const more = useBranchMore(parent);
	if (!more) return null;
	return (
		<MobileRow
			as="button"
			depth={depth}
			label="Show more"
			data-branch-more={parent}
			onClick={() => onMore(parent)}
		/>
	);
}

// -- Specs ----------------------------------------------------------------------

function Specs({
	registered,
	expanded,
	toggle,
	notify,
}: {
	registered: Registered[];
	expanded: Set<string>;
	toggle: (key: string) => void;
	notify: Notify;
}) {
	const groups = useMemo(() => addGroups(registered).filter((g) => g.pkg), [registered]);
	const { busy, reload } = useSpecsReload(registered, notify);
	if (!groups.length) return null;
	const make = (entry: Registered) => {
		createPlane(entry, undefined, (planeId) => leaveThen(() => openPlane(planeId)));
	};
	return (
		<MobileSection
			label="Specs"
			title="Specs"
			trail={
				<IconButton
					variant="ghost"
					size="lg"
					ring="inset"
					aria-label="Reload specs"
					onClick={reload}
				>
					<RotateCw data-busy={busy || undefined} className={sidebarReloadIcon(busy)} />
				</IconButton>
			}
		>
			{groups.map(({ pkg, entries }) => {
				const key = groupKey(pkg);
				const open = expanded.has(key);
				return (
					<div key={pkg}>
						<MobileRow
							as="button"
							aria-expanded={open}
							onClick={() => toggle(key)}
							icon={<Package />}
							label={pkg}
							trail={<RowChevron open={open} />}
						/>
						{open
							? entries.map((entry) => (
									<MobileRow
										key={entry.name}
										as="button"
										depth={1}
										onClick={() => make(entry)}
										icon={<NodeIcon icon={entry.icon} spec={entry.name} />}
										label={entry.label}
									/>
								))
							: null}
					</div>
				);
			})}
		</MobileSection>
	);
}
