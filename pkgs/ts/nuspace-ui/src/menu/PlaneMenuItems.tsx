// A plane's menu: the one item list behind every menu that acts on a plane,
// wherever the plane shows. A Planes tree row's (`...` and right-click,
// ../sidebar/PlanesTree.tsx), a pane's header (`...`, right-click, and a
// click on its own name or icon, ../pane/PaneHeader.tsx) and a tray pane's
// header (`...` and right-click, ../tray/TrayLayer.tsx) all draw this list.
// Each says where it is (`place`) and hands the actions it has; the list
// keeps the same groups, in the same order, with the same icons and labels,
// so every one reads as one menu that shows more or less of itself.
//
//   plane info  icon and name, path, the id (a click copies it), and the
//               plane's facts where the place asks for them
//               (../pane/PlaneInfoBlock.tsx)
//   run info    the run's state and rows, where a pane runs it
//   links       Copy link (the path url), Copy permalink (the `/c/@<id>`
//               url, which survives renames and moves), each with the
//               pane's params, a toast saying so
//   open        Open (or Move to stage), Open to the side (or Move to the
//               side), Open in tray (or Move to tray), Open in a new desk,
//               Open in new tab
//   place       Close
//   plane       Add plane inside, Rename..., Change icon...
//   run         Restart plane
//   view        the plane's view flags (./ViewRows.tsx), on a pane only
//   delete      Delete plane
//
// A group with nothing in it takes no separator.
//
// Where a row shows is the place's (`PLACE_ROWS`) and the plane's viewer's
// (`VIEWER_ROWS`), and then only when the caller hands its action: a solo
// home plane has no move to the tray, a system plane no delete. The view
// group is a pane's: a Planes tree row has none. A plane the inspector draws
// has no Rename..., Change icon..., restart or view group; a place that
// does not know the viewer (a tree row) goes by its own rows alone. A system
// plane keeps Rename... and Change icon...: system only protects it from a
// delete and a transfer, server side too. An open says "Open";
// one that takes the pane itself away from where it is says "Move": a tray
// pane moves to the stage or to the side, a stage pane moves to the tray.
// The tray holds a plane once: a plane already there opens in its tray
// (../tray/store.ts `trayPlane`). A plane that
// has not landed (`landed` false: loading, or absent) gets its head, its
// links and Close only.
//
// Rename... and Change icon... open the plane dialog (./PlaneDialog.tsx),
// on the name or on the picker, with the place's way to write them.
//
// The facts and the run are asked for as the list mounts, which is as its
// menu opens: each open asks again (../plane/info.ts). A pane asks its own
// node, which answers with the run too; a tree row asks the sidebar, which
// answers with the facts alone. Until the answer lands they are skeletons.

import type { Path } from "@nustackdev/ui-core";
import { DropdownMenuDetail, DropdownMenuDetails } from "@nustackdev/ui-kit";
import {
	Check,
	Columns3,
	ExternalLink,
	FileText,
	Hash,
	Link,
	Link2,
	Maximize2,
	PanelRight,
	Pen,
	PictureInPicture2,
	Plus,
	RotateCcw,
	SmilePlus,
	Trash2,
	X,
} from "lucide-react";
import { Fragment, useEffect } from "react";
import { copyWithToast, useCopyRow } from "../core/clipboard";
import { hrefFor, openInNewTab, type Params, pathHref } from "../core/router";
import { planeMenuHead, planeMenuId } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { PlaneFacts, RunFacts } from "../pane/PlaneInfoBlock";
import { clearPanePlaneInfo } from "../pane/state";
import { TITLE_FALLBACK } from "../pane/titles";
import type { ViewerKind } from "../plane/types";
import { NEW_INSIDE_KEYS, openAddPlane } from "../sidebar/add";
import { OPEN_KEYS, SIDE_KEYS } from "../sidebar/keys";
import { newDeskWith } from "../sidebar/newDesk";
import { openPlaneDialog, type PlaneEdit } from "./dialog";
import type { MenuParts } from "./parts";
import { type PlaneView, viewRows } from "./ViewRows";

/** Where a plane's menu is: a Planes tree row, or a pane in a strip, a plane item, solo or a tray. */
export type Place = "sidebar" | "strip" | "item" | "solo" | "tray";

/** A row a place may show. The rest every place shows. */
export type PlaceRow = "open" | "side" | "tray" | "close" | "run" | "view";

/** Each place's own rows, each with its label where it has one (`view` names its group). */
export const PLACE_ROWS: Record<Place, Partial<Record<PlaceRow, string>>> = {
	sidebar: { open: "Open", side: "Open to the side", tray: "Open in tray" },
	strip: { tray: "Move to tray", close: "Close", run: "Restart plane", view: "View" },
	item: { tray: "Move to tray", close: "Close", run: "Restart plane", view: "View" },
	solo: { side: "Open to the side", tray: "Move to tray", run: "Restart plane", view: "View" },
	tray: {
		open: "Move to stage",
		side: "Move to the side",
		close: "Close",
		run: "Restart plane",
		view: "View",
	},
};

/** A row only some viewers' planes take. */
export type ViewerRow = "edit" | "run" | "view";

/**
 * Each viewer's rows: a plane the web viewer draws takes them all; one the
 * inspector draws (no web ui) none, as it runs nothing and has no web flags.
 */
export const VIEWER_ROWS: Record<ViewerKind, readonly ViewerRow[]> = {
	web: ["edit", "run", "view"],
	inspector: [],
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
	/** The params its links carry, read as one is copied: the pane's. None for a tree row. */
	params?: () => Params;
	/**
	 * Where the plane's info lands (`path`, the facts, and on a pane its run)
	 * and how to ask for it (`ask`), as the menu opens. Left out for none.
	 */
	info?: PlaneInfoAsk;
	/** Which viewer draws the plane (`VIEWER_ROWS`). Left out where the place does not know. */
	viewer?: ViewerKind;
	/** False while the plane has not landed, or is absent: the head, links and Close only. */
	landed?: boolean;
	/** Open, or Move to stage. */
	open?: () => void;
	/** Open to the side, or Move to the side. */
	side?: () => void;
	/** Open in tray, or Move to tray. */
	tray?: () => void;
	close?: () => void;
	/** Add plane inside. A child of the plane, opened as usual, when left out. */
	add?: () => void;
	/** Rename... and Change icon...: the plane dialog, writing the place's way. */
	edit?: PlaneEdit;
	restart?: () => void;
	/** The view group: the plane's flags, on a pane that can read and set them (`VIEWER_ROWS`). */
	view?: PlaneView;
	/** Null or left out for a plane that cannot be deleted. */
	remove?: (() => void) | null;
	/** Where focus goes as the plane dialog closes. */
	onDialogDone?: () => void;
};

/** Where a plane's info lands, and how a menu opening asks for it. */
export type PlaneInfoAsk = { path: Path; ask: () => void };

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
	// The viewer's rows: every one where the place does not know the viewer.
	const takes = (row: ViewerRow) => a.viewer === undefined || VIEWER_ROWS[a.viewer].includes(row);
	const sidebar = a.place === "sidebar";
	const edit = landed && takes("edit") ? a.edit : undefined;
	const dialog = (focus: "name" | "icon") =>
		edit && openPlaneDialog({ planeId: id, ...edit, focus, onDone: a.onDialogDone });

	const info = [
		<PlaneHead key="head" parts={parts} {...a} />,
		landed && a.info ? <PlaneFacts key="facts" path={a.info.path} planeId={id} /> : null,
	];

	const run =
		landed && a.info && rows.run !== undefined && takes("run")
			? [<RunFacts key="run" panePath={a.info.path} Label={parts.Label} />]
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

	const open = landed
		? [
				can("open", a.open) ? (
					<Item key="open" onSelect={a.open}>
						{sidebar ? <FileText /> : <Maximize2 />}
						{rows.open}
						{sidebar ? <Shortcut keys={OPEN_KEYS} /> : null}
					</Item>
				) : null,
				can("side", a.side) ? (
					<Item key="side" onSelect={a.side}>
						<PanelRight />
						{rows.side}
						{sidebar ? <Shortcut keys={SIDE_KEYS} /> : null}
					</Item>
				) : null,
				can("tray", a.tray) ? (
					<Item key="tray" onSelect={a.tray}>
						<PictureInPicture2 />
						{rows.tray}
					</Item>
				) : null,
				<Item key="new-desk" onSelect={() => newDeskWith(id)}>
					<Columns3 />
					Open in a new desk
				</Item>,
				<Item key="tab" onSelect={() => openInNewTab(id)}>
					<ExternalLink />
					Open in new tab
				</Item>,
			]
		: [];

	// Close is there for a plane that has not landed too: an absent pane leaves by it.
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
				<Item key="add" onSelect={a.add ?? (() => openAddPlane({ parent: id }))}>
					<Plus />
					Add plane inside
					<Shortcut keys={NEW_INSIDE_KEYS} />
				</Item>,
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
			]
		: [];

	const restart =
		can("run", a.restart) && takes("run")
			? [
					<Item key="restart" onSelect={a.restart}>
						<RotateCcw />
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

	const groups = [info, run, links, open, place, plane, restart, view, remove]
		.map((g) => g.filter(Boolean))
		.filter((g) => g.length > 0);

	return (
		<>
			{a.info && landed ? <AskInfo info={a.info} /> : null}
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

/** Ask for the plane's info, once per mount: the menu is opening. Loading until it lands. */
function AskInfo({ info }: { info: PlaneInfoAsk }) {
	// biome-ignore lint/correctness/useExhaustiveDependencies: once per open, as it opened.
	useEffect(() => {
		clearPanePlaneInfo(info.path);
		info.ask();
	}, []);
	return null;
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
