// The phone's Add plane: a bottom sheet with nuverse's empty plane on top and
// every other registered plane under it, by package. Desktop's popup is a searchable
// palette; the phone's list is short enough to scroll, and a pick is a tap.
//
// The request is desktop's (../../sidebar/add.ts): the sidebar's +, the
// Planes title's + and a row's "Add plane inside" all open it. The new plane
// is made where the request says, its parent opened so its row shows, and the
// sidebar closes onto it: in the pane it was asked from, as a link there
// goes (../../core/open.ts `follow`), else full.

import { BottomSheet, BottomSheetContent, BottomSheetItem } from "@nustackdev/ui-kit";
import { Fragment } from "react";
import { follow } from "../../core/open";
import { openPlane } from "../../core/router";
import { mobileSheetGroup, mobileSheetLabel, mobileSheetNote } from "../../design";
import { NodeIcon } from "../../icon/NodeIcon";
import { closeAddPlane, createPlane, useAddRequest } from "../../sidebar/add";
import type { Notify } from "../../sidebar/ops";
import { EMPTY_SPEC, type Registered, ROOT_ID } from "../../sidebar/types";
import { leaveThen } from "./open";

/** The registered planes by package, packages in the order they first show. */
export function addGroups(registered: Registered[]): { pkg: string; entries: Registered[] }[] {
	const by = new Map<string, Registered[]>();
	for (const entry of registered) {
		const dot = entry.name.indexOf(".");
		const pkg = dot > 0 ? entry.name.slice(0, dot) : "";
		const list = by.get(pkg) ?? [];
		list.push(entry);
		by.set(pkg, list);
	}
	return [...by.entries()].map(([pkg, entries]) => ({ pkg, entries }));
}

export function AddPlaneSheet({
	registered,
	notify,
	expand,
}: {
	registered: Registered[];
	notify: Notify;
	/** Open a plane's row, so the new one under it shows. */
	expand: (id: string) => void;
}) {
	const request = useAddRequest();
	const inside = request && request.parent !== ROOT_ID ? request.parent : "";
	// nuverse's empty plane pinned on top, as desktop's popup has it.
	const empty = registered.find((e) => e.name === EMPTY_SPEC);
	const rest = empty ? registered.filter((e) => e !== empty) : registered;

	const pick = (entry: Registered) => {
		const req = request;
		closeAddPlane();
		if (!req) return;
		if (inside) expand(inside);
		createPlane(notify, entry, req.parent, (planeId) =>
			leaveThen(() => {
				if (req.pane) follow({ plane: planeId, params: {} }, req.pane, req.tray);
				else openPlane(planeId);
			}),
		);
	};

	const row = (entry: Registered) => (
		<BottomSheetItem key={entry.name} onClick={() => pick(entry)} data-spec={entry.name}>
			<NodeIcon icon={entry.icon} spec={entry.name} />
			<span className={mobileSheetLabel}>{entry.label}</span>
		</BottomSheetItem>
	);

	return (
		<BottomSheet open={request !== null} onOpenChange={(open) => (open ? null : closeAddPlane())}>
			<BottomSheetContent title={inside ? "Add plane inside" : "Add plane"}>
				{empty ? row(empty) : null}
				{addGroups(rest).map(({ pkg, entries }) => (
					<Fragment key={pkg || "_"}>
						{pkg ? <div className={mobileSheetGroup}>{pkg}</div> : null}
						{entries.map(row)}
					</Fragment>
				))}
				{registered.length ? null : (
					<p className={mobileSheetNote}>No packages offer planes in this space.</p>
				)}
			</BottomSheetContent>
		</BottomSheet>
	);
}
