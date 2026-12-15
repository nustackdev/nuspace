// The PlaneRef, the phone's face: the same node, the same props, the same
// writes as desktop's (../base/PlaneRef.tsx), flattened for a phone. Registered
// for the wire type `Plane` by the mobile shell (../../mobile/refs.ts).
//
// Its cells one under another at the full width, in the reading order
// desktop's keyboard walks (a Layout's strips column by column), each in a
// bare CellFrame (../../cellframe): no gutters, no grips, no strips, no `/`
// menu, no box select, no drag or resize. The phone reads and uses a plane,
// it does not lay one out.
//
// Membership is reached through sheets (every menu is a kit menu, drawn as
// a bottom sheet on the phone). The slot's header + (../../mobile/MobileSlot.tsx,
// shown while `usePlaneOffers` says the plane takes an add) opens the add
// menu (../membership/AddCellMenu.tsx), which always appends, through the arrangement's
// add (../base/writes.ts): the phone never inserts between cells. Editing cells
// (../../mobile/plane/editing.ts), a tap on a cell opens its options
// (../../mobile/plane/CellMenu.tsx) with its facts, View source and, with
// the remove switch on, Delete. Only the plane on screen (the slot host's
// `active`) is edited or added to. Viewport drives the screen's own
// scroller as it drives desktop's slot, and a List draws through its List
// (../arrangement/list/List.tsx) as desktop's does.

import type { Path } from "@nustackdev/ui-core";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mobilePlaneEmpty } from "../../design";
import { CellMenu, openSource, SourceScreen } from "../../mobile/plane/CellMenu";
import { useEditing } from "../../mobile/plane/editing";
import { MobileCell } from "../../mobile/plane/MobileCell";
import { deletedCells } from "../../refs/toast";
import { useDrawnRun, useUiPath } from "../../slot/address";
import { Fallback } from "../../slot/Fallback";
import { useCellSpecs } from "../../slot/stage";
import { createToken, onCreated } from "../../space/create";
import { restartNode } from "../../space/ref";
import { List } from "../arrangement/list/List";
import { PROTOCOL_FALLBACK, usePlaneRef } from "../base/face";
import { canOf, readable, usePlaneOrder, usePlaneProps } from "../base/ref";
import type { CellSpec } from "../base/types";
import { AddCellMenu } from "../membership/AddCellMenu";

/** What the slot around the PlaneRef of `plane` in `slot` offers: its header's +, the menu's Edit cells. */
export function usePlaneOffers(
	shell: Path,
	slot: string,
	plane: string,
): { adds: boolean; cells: boolean } {
	const at = useUiPath(shell, slot, plane);
	const props = usePlaneProps(at);
	const listed = usePlaneOrder(at).length > 0;
	const cells = props.arrangement.kind === "layout" ? props.arrangement.rows.length > 0 : listed;
	return useMemo(() => ({ adds: canOf(props).append, cells }), [props, cells]);
}

export function PhonePlane({ path }: { path: Path }) {
	const content = useRef<HTMLDivElement | null>(null);
	const { props, can, at, host, writes, ids: order, rows, list } = usePlaneRef(path, content);
	const cellSpecs = useCellSpecs(at.shell);
	const { shell, slot, plane } = at;
	const run = useDrawnRun(shell, slot);

	// Deleted here and not yet painted gone by the prog: out of sight meanwhile.
	const [leaving, setLeaving] = useState<string[]>([]);
	const ids = useMemo(() => order.filter((id) => !leaving.includes(id)), [order, leaving]);

	// The cell just added comes into view once both its id and the cell are
	// here; a windowed List's through its list, as it may not be mounted yet.
	const added = useRef<string | null>(null);
	const handle = list?.virtualize ? list.handle : null;
	const reveal = useCallback(() => {
		const id = added.current;
		if (!id) return;
		if (handle) {
			if (handle.current?.scrollToKey(id, { align: "nearest", smooth: true })) added.current = null;
			return;
		}
		const el = content.current?.querySelector(`[data-cell="${CSS.escape(id)}"]`);
		if (!el) return;
		added.current = null;
		el.scrollIntoView({ block: "nearest", behavior: "smooth" });
	}, [handle]);

	// What the prog painted: deletes done with, an added cell in view.
	useEffect(() => {
		const live = new Set(order);
		setLeaving((ids) => (ids.some((id) => !live.has(id)) ? ids.filter((id) => live.has(id)) : ids));
		reveal();
	}, [order, reveal]);

	// Only the plane on screen is edited: a desk's other pages stay as they are.
	const editing = useEditing() === plane && host.active;
	const [pressed, setPressed] = useState<string | null>(null);
	const [source, setSource] = useState<string | null>(null);

	if (!readable(props.protocol)) return <Fallback slot={slot} fallback={PROTOCOL_FALLBACK} />;

	const onAdd = (spec: CellSpec) => {
		const token = createToken();
		onCreated(token, (id) => {
			added.current = id;
			reveal();
		});
		writes.create(token, spec.name, order.at(-1) ?? null, rows);
	};
	const drawCell = (id: string) => (
		<MobileCell
			key={id}
			shell={shell}
			slot={slot}
			plane={plane}
			id={id}
			pressed={pressed === id}
			editing={editing}
			onOptions={() => setPressed(id)}
		/>
	);
	const onDelete = (id: string) => {
		writes.remove([id]);
		setLeaving((ids) => [...ids, id]);
		deletedCells([id], plane);
	};

	return (
		<div ref={content} data-plane-ref={plane}>
			{list ? (
				<List {...list} ids={ids} content={content} spaced={false}>
					{drawCell}
				</List>
			) : (
				ids.map(drawCell)
			)}
			{ids.length === 0 ? (
				<p className={mobilePlaneEmpty}>
					{can.append ? "No cells yet. Tap + to add one." : "No cells on this plane."}
				</p>
			) : null}
			<CellMenu
				plane={plane}
				slot={slot}
				run={run}
				id={pressed && ids.includes(pressed) ? pressed : null}
				removable={can.remove}
				onClose={() => setPressed(null)}
				onRestart={(id) => restartNode(slot, id)}
				onSource={(id) => {
					setSource(id);
					openSource();
				}}
				onDelete={onDelete}
			/>
			{host.active ? (
				<SourceScreen plane={plane} id={source && ids.includes(source) ? source : null} />
			) : null}
			{can.append && host.active ? <AddCellMenu cellSpecs={cellSpecs} onPick={onAdd} /> : null}
		</div>
	);
}
