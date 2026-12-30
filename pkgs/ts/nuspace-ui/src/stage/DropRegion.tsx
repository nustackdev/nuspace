// The stage as a place to drop on: around what it shows, whether that is one
// Cell or a desk. It takes a Cell from the tree, an item or a pane of a desk
// and the header of a Viewer (../drag/payload.ts), and nothing else, so a file
// goes on to the Page under it.
//
// Where it lands (./aim.ts) is drawn as the region that the drop makes, saying
// what it does in the words of the sidebar, and it glides from one to the next.
// One that is refused for a reason is drawn over the whole pane, dashed, saying
// why, and is not offered.

import { Badge, cn } from "@nustackdev/ui-kit";
import type * as React from "react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { paramsOf } from "../core/router";
import { deskDropGlide, deskDropRefused, deskDropRegion, stageArea } from "../design";
import {
	canDrop,
	canDropOnSolo,
	dropInFull,
	dropOn,
	dropOnSolo,
	dropSays,
	idleInFull,
	whyNot,
	whyNotInFull,
	whyNotOnSolo,
} from "../desk/dnd";
import { dragging, dragKind, readDrag } from "../drag/payload";
import { aimAt, type Box, regionOf, type Shown, type StageAim } from "./aim";

/** Where a drag is aimed: the drop, what it says, and what it takes of the stage. */
type Aimed = { aim: StageAim; label: string; refused: boolean; box: Box };

/** What a drop there says, and whether it is refused. Null where nothing is to be said. */
function judge(shown: Shown, aim: StageAim): Pick<Aimed, "label" | "refused"> | null {
	const payload = dragging();
	const no = (why: string | null) => (why ? { label: why, refused: true } : null);
	if (aim.kind === "full") {
		if (idleInFull(payload)) return null;
		return no(whyNotInFull(payload)) ?? { label: "Open in full", refused: false };
	}
	if (aim.kind === "beside") {
		if (shown.kind !== "solo") return null;
		if (!canDropOnSolo(payload, shown.cell)) return no(whyNotOnSolo(payload));
		const { label } = dropSays(null, { kind: "onto", desk: "", item: "", edge: aim.edge });
		return { label, refused: false };
	}
	if (canDrop(payload, aim)) return { label: dropSays(payload, aim).label, refused: false };
	return no(whyNot(payload, aim));
}

export function DropRegion({ shown, children }: { shown: Shown; children: ReactNode }) {
	const [aimed, setAimed] = useState<Aimed | null>(null);
	// It glides only from where it was drawn before.
	const drawn = useRef(false);
	useEffect(() => {
		drawn.current = aimed !== null;
	}, [aimed]);

	const show = useCallback(
		(next: Aimed | null) =>
			setAimed((was) => (JSON.stringify(was) === JSON.stringify(next) ? was : next)),
		[],
	);

	// Also a drag that ends elsewhere.
	useEffect(() => {
		const clear = () => show(null);
		document.addEventListener("dragend", clear);
		document.addEventListener("drop", clear);
		return () => {
			document.removeEventListener("dragend", clear);
			document.removeEventListener("drop", clear);
		};
	}, [show]);

	const aimOf = (e: React.DragEvent<HTMLElement>): Aimed | null => {
		if (!dragKind(e.dataTransfer.types)) return null;
		const [el, stage] = [e.target as Element, e.currentTarget];
		const aim = aimAt(shown, el, e.clientX, e.clientY, stage);
		const said = aim && judge(shown, aim);
		return said && { aim, ...said, box: regionOf(aim, el, stage, said.refused) };
	};

	return (
		<div
			role="none"
			className={cn(stageArea, "overflow-hidden")}
			onDragOver={(e) => {
				const next = aimOf(e);
				show(next);
				if (!next || next.refused) return;
				e.preventDefault();
				e.dataTransfer.dropEffect = "move";
			}}
			onDragLeave={(e) => {
				if (!e.currentTarget.contains(e.relatedTarget as Node | null)) show(null);
			}}
			onDrop={(e) => {
				const next = aimOf(e);
				const payload = readDrag(e.dataTransfer);
				show(null);
				if (!next || next.refused || !payload) return;
				e.preventDefault();
				const { aim } = next;
				if (aim.kind === "full") dropInFull(payload);
				else if (aim.kind !== "beside") dropOn(payload, aim);
				else if (shown.kind === "solo")
					dropOnSolo(payload, { cell: shown.cell, params: paramsOf(shown.cell) }, aim.edge);
			}}
		>
			{children}
			{aimed ? (
				<div
					aria-hidden="true"
					data-drop-region=""
					className={cn(
						aimed.refused ? deskDropRefused : deskDropRegion,
						drawn.current && deskDropGlide,
					)}
					style={aimed.box}
				>
					<Badge variant={aimed.refused ? "outline" : undefined}>{aimed.label}</Badge>
				</div>
			) : null}
		</div>
	);
}
