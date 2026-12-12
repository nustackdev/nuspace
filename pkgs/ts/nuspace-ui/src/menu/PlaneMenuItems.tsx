// A plane's menu: the one item list behind every menu that acts on a plane,
// wherever the plane shows. A Planes tree row's (`...` and right-click,
// ../sidebar/PlanesTree.tsx), a slot's header (`...`, right-click, and a
// click on its own name or icon, ../slot/SlotHeader.tsx), a tray slot's
// header (`...` and right-click, ../tray/TrayLayer.tsx), and on the phone a
// sidebar row's long-press and a plane screen's ⋯ (../mobile/) all draw this
// list. On the phone the kit draws the same menu as a bottom sheet.
// Each says where it is (`place`) and hands the actions it has; the list
// keeps the same groups, in the same order, with the same icons and labels,
// so every one reads as one menu that shows more or less of itself.
//
//   info        icon and name, path, the id (a click copies it), and the
//               plane's facts where the place asks for them
//               (./PlaneInfoBlock.tsx); then the run's state and
//               rows, where a slot runs it
//   links       Copy link (the path url), Copy permalink (the `/c/@<id>`
//               url, which survives renames and moves), each with the
//               slot's params, a toast saying so
//   open        Open (a tree row's alone) or Open in full, Open to the
//               side, Open in a new desk, Open in tray (`OPEN_ROWS`), but
//               the spot the plane is in
//   actions     Restart, Close, Delete plane
//   edits       Rename..., Change icon..., Add plane inside, Edit cells
//               (the phone's, where it hands one), then the plane's view
//               flags (./ViewRows.tsx), on a slot only
//
// A group with nothing in it takes no separator.
//
// The open rows are every place's alike: which show goes by where the plane
// is on screen, not by the menu it is asked from (./openRows.ts). The row of
// the spot it is in already is left out (full: Open in full; the current
// desk: Open to the side and Open in a new desk; the tray: Open in tray), as
// is Open in tray on home's own plane shown full. Open is a tree row's alone,
// as elsewhere the plane is open already; it is full, so a tree row has no
// Open in full beside it. Open to the side and Open in tray are the
// desktop's: a menu shows them only when handed their moves (`desktop`),
// which the phone never hands. A move runs through `leave` where the place
// has one: the phone's sidebar screen closes before the plane opens.
//
// Where the other rows show is the place's (`PLACE_ROWS`) and the plane's
// viewer's (`VIEWER_ROWS`), and then only when the caller hands its action:
// a system plane has no delete. The view group is a slot's: a Planes tree
// row has none. A plane the inspector draws has no Rename..., Change
// icon..., restart or view group; a place that does not know the viewer (a
// tree row) goes by its own rows alone. A system plane keeps Rename... and
// Change icon...: system only protects it from a delete and a transfer,
// server side too. A plane that has not landed (`landed` false: loading, or
// absent) gets its head, its links and Close only.
//
// Rename... and Change icon... open the plane dialog (./PlaneDialog.tsx),
// on the name or on the picker, with the place's way to write them.
//
// The facts and the run are asked for as the list mounts, which is as its
// menu opens: each open asks SpaceRef `info` again (../space/info.ts). A
// slot asks with its slot, so the answer carries the run too; a tree row
// asks with none and hears the facts alone. Until it lands they are skeletons.

import { DropdownMenuDetail, DropdownMenuDetails } from "@nustackdev/ui-kit";
import { Check, Hash, Link, Link2, Pen, Plus, SmilePlus, SquarePen, Trash2, X } from "lucide-react";
import { Fragment } from "react";
import { copyWithToast, useCopyRow } from "../core/clipboard";
import { hrefFor, type Params, pathHref, useRoute } from "../core/router";
import { planeMenuHead, planeMenuId } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { NEW_INSIDE_KEYS, openAddPlane } from "../sidebar/add";
import { OPEN_KEYS } from "../sidebar/keys";
import { TITLE_FALLBACK } from "../slot/titles";
import type { ViewerKind } from "../slot/viewer";
import { coercePlaneInfo, type PlaneInfo, useInfo } from "../space/info";
import { openPlaneDialog, type PlaneEdit } from "./dialog";
import {
	type DesktopMoves,
	isDesktopRow,
	OPEN_ACTS,
	OPEN_ICONS,
	OPEN_ROWS,
	type OpenRow,
	openRows,
	RESTART,
	RestartIcon,
} from "./openRows";
import { PlaneFacts, RunFacts } from "./PlaneInfoBlock";
import type { MenuParts } from "./parts";
import { type PlaneView, viewRows } from "./ViewRows";

/** Where a plane's menu is: a Planes tree row, or a slot in a strip, a plane item, solo or a tray. */
export type Place = "sidebar" | "strip" | "item" | "solo" | "tray";

/** A row a place may show. The rest every place shows. */
export type PlaceRow = "close" | "run" | "view";

/** Each place's own rows, each with its label where it has one (`view` names its group). */
export const PLACE_ROWS: Record<Place, Partial<Record<PlaceRow, string>>> = {
	sidebar: {},
	strip: { close: "Close", run: RESTART, view: "View" },
	item: { close: "Close", run: RESTART, view: "View" },
	solo: { run: RESTART, view: "View" },
	tray: { close: "Close", run: RESTART, view: "View" },
};

/** A row only some viewers' planes take. */
export type ViewerRow = "edit" | "run" | "view";

/**
 * Each viewer's rows: a plane that draws itself takes them all; one the
 * explorer draws none, as it runs nothing and keeps no plane props.
 */
export const VIEWER_ROWS: Record<ViewerKind, readonly ViewerRow[]> = {
	plane: ["edit", "run", "view"],
	explorer: [],
};

/** The link rows. */
export const COPY_LINK = "Copy link";
export const COPY_PERMALINK = "Copy permalink";

export type PlaneMenuProps = {
	planeId: string;
	place: Place;
	/** The head: the plane's name as the place has it, "" for none yet. */
	title: string;
	/** Its stored icon, as the place has it. */
	icon?: unknown;
	/** Its path's names from the top, root left out: the head's path and Copy link. Null while unknown. */
	names: readonly string[] | null;
	/** The params its links carry, read as one is copied: the slot's. None for a tree row. */
	params?: () => Params;
	/**
	 * Ask for the plane's info as the menu opens: its facts, and with a
	 * `slot` its run there. Left out for none.
	 */
	info?: PlaneInfoAsk;
	/** Which viewer draws the plane (`VIEWER_ROWS`). Left out where the place does not know. */
	viewer?: ViewerKind;
	/** False while the plane has not landed, or is absent: the head, links and Close only. */
	landed?: boolean;
	close?: () => void;
	/** Add plane inside. A child of the plane, opened as usual, when left out. */
	add?: () => void;
	/** Rename... and Change icon...: the plane dialog, writing the place's way. */
	edit?: PlaneEdit;
	restart?: () => void;
	/** The view group: the plane's kept props, on a slot that can read and set them (`VIEWER_ROWS`). */
	view?: PlaneView;
	/** Null or left out for a plane that cannot be deleted. */
	remove?: (() => void) | null;
	/** Open to the side and Open in tray: a desktop menu's alone. Left out, neither row shows. */
	desktop?: DesktopMoves;
	/** How an open row's move runs: at once unless set. The phone's sidebar closes first. */
	leave?: (move: () => void) => void;
	/** Edit cells: the phone's mode where a tap on a cell opens its options. */
	editCells?: () => void;
	/** Where focus goes as the plane dialog closes. */
	onDialogDone?: () => void;
};

/** What a menu opening asks `info` with: the plane's parent where known, the slot whose run where there is one. */
export type PlaneInfoAsk = { parent?: string; slot?: string };

/** A plane's path link: its path url with `params`, absolute. */
export function pathLink(names: readonly string[], params: Params = {}): string {
	return `${window.location.origin}${pathHref(names, params)}`;
}

/** A plane's permalink: its `/c/@<id>` url with `params`, absolute. */
export function planeLink(planeId: string, params: Params = {}): string {
	return `${window.location.origin}${hrefFor(planeId, params)}`;
}

export function PlaneMenuItems({ parts, ...a }: PlaneMenuProps & { parts: MenuParts }) {
	const { Item, Separator, Shortcut } = parts;
	const id = a.planeId;
	const rows = PLACE_ROWS[a.place];
	const landed = a.landed !== false;
	const params = () => a.params?.() ?? {};
	const can = (row: PlaceRow, act: (() => void) | undefined) =>
		landed && rows[row] !== undefined && act !== undefined;
	// Read as the menu draws: home shown full has no Open in tray.
	useRoute();
	// The viewer's rows: every one where the place does not know the viewer.
	const takes = (row: ViewerRow) => a.viewer === undefined || VIEWER_ROWS[a.viewer].includes(row);
	const sidebar = a.place === "sidebar";
	const edit = landed && takes("edit") ? a.edit : undefined;
	const dialog = (focus: "name" | "icon") =>
		edit && openPlaneDialog({ planeId: id, ...edit, focus, onDone: a.onDialogDone });

	const asked = usePlaneInfo(landed && a.info ? { id, ...a.info } : null);
	const info = [
		<PlaneHead key="head" parts={parts} {...a} />,
		landed && a.info ? <PlaneFacts key="facts" info={asked} planeId={id} /> : null,
	];

	const run =
		landed && a.info?.slot && rows.run !== undefined && takes("run")
			? [<RunFacts key="run" info={asked} Label={parts.Label} />]
			: [];

	const links = [
		a.names ? (
			<Item key="link" onSelect={() => void copyWithToast(pathLink(a.names ?? [], params()))}>
				<Link />
				{COPY_LINK}
			</Item>
		) : null,
		<Item key="permalink" onSelect={() => void copyWithToast(planeLink(id, params()))}>
			<Link2 />
			{COPY_PERMALINK}
		</Item>,
	];

	// The key a tree row's Open takes.
	const keys: Partial<Record<OpenRow, readonly string[]>> = sidebar ? { open: OPEN_KEYS } : {};
	const desktop = a.desktop;
	const leave = a.leave ?? ((move: () => void) => move());
	const open = landed
		? openRows(id, sidebar, desktop !== undefined).map((row) => {
				const Icon = OPEN_ICONS[row];
				const shortcut = keys[row];
				const move = () => (isDesktopRow(row) ? desktop?.[row](id) : OPEN_ACTS[row](id));
				return (
					<Item key={row} onSelect={() => leave(move)}>
						<Icon />
						{OPEN_ROWS[row]}
						{shortcut ? <Shortcut keys={shortcut} /> : null}
					</Item>
				);
			})
		: [];

	// Close is there for a plane that has not landed too: an absent slot leaves by it.
	const place =
		rows.close !== undefined && a.close
			? [
					<Item key="close" onSelect={a.close}>
						<X />
						{rows.close}
					</Item>,
				]
			: [];

	const plane = landed
		? [
				edit ? (
					<Item key="rename" onSelect={() => dialog("name")}>
						<Pen />
						Rename…
					</Item>
				) : null,
				edit ? (
					<Item key="icon" onSelect={() => dialog("icon")}>
						<SmilePlus />
						Change icon…
					</Item>
				) : null,
				<Item key="add" onSelect={a.add ?? (() => openAddPlane({ parent: id }))}>
					<Plus />
					Add plane inside
					<Shortcut keys={NEW_INSIDE_KEYS} />
				</Item>,
				a.editCells ? (
					<Item key="cells" onSelect={a.editCells}>
						<SquarePen />
						Edit cells
					</Item>
				) : null,
			]
		: [];

	const restart =
		can("run", a.restart) && takes("run")
			? [
					<Item key="restart" onSelect={a.restart}>
						<RestartIcon />
						{rows.run}
					</Item>,
				]
			: [];

	const view =
		landed && rows.view !== undefined && takes("view") && a.view ? viewRows(parts, a.view) : [];

	const remove =
		landed && a.remove
			? [
					<Item key="delete" variant="danger" onSelect={a.remove}>
						<Trash2 />
						Delete plane
					</Item>,
				]
			: [];

	// Info, links, opens, actions, then the edits to the plane's name, icon, children and view.
	const groups = [
		[...info, ...run],
		links,
		open,
		[...restart, ...place, ...remove],
		[...plane, ...view],
	]
		.map((g) => g.filter(Boolean))
		.filter((g) => g.length > 0);

	return (
		<>
			{groups.map((g, i) => (
				// biome-ignore lint/suspicious/noArrayIndexKey: the groups are fixed, in a fixed order.
				<Fragment key={i}>
					{i > 0 ? <Separator /> : null}
					{g}
				</Fragment>
			))}
		</>
	);
}

/** The plane's info, asked once as the menu mounts: it is opening. Null until it lands. */
function usePlaneInfo(
	ask: { id: string; parent?: string; slot?: string } | null,
): PlaneInfo | null {
	return useInfo(ask, coercePlaneInfo);
}

/** The plane's head: its icon and name, its path, and its id, a row that copies it. */
function PlaneHead({ parts, ...a }: PlaneMenuProps & { parts: MenuParts }) {
	const { Item, Label, Shortcut } = parts;
	const copy = useCopyRow(a.planeId);
	return (
		<>
			<Label className={planeMenuHead}>
				<NodeIcon icon={a.icon} id={a.planeId} />
				<span className="min-w-0 flex-1 truncate">{a.title || TITLE_FALLBACK}</span>
			</Label>
			{a.names ? (
				<DropdownMenuDetails>
					<DropdownMenuDetail label="Path" mono>
						/{a.names.join("/")}
					</DropdownMenuDetail>
				</DropdownMenuDetails>
			) : null}
			<Item onSelect={copy.onSelect} aria-label="Copy plane ID">
				{copy.copied ? <Check /> : <Hash />}
				<span className={planeMenuId}>{a.planeId}</span>
				<Shortcut>{copy.copied ? "Copied" : "Copy"}</Shortcut>
			</Item>
		</>
	);
}

/** What callers build the props from. */
export type { PlaneEdit, PlaneView };
export { OPEN_ROWS, type OpenRow };
