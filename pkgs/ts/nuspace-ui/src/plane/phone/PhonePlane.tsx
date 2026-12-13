// The PlaneRef, the phone's face: the same node, the same props, the same
// writes as desktop's (../PlaneRef.tsx), flattened for a phone. Registered
// for the wire type `Plane` by the mobile shell (../../mobile/refs.ts).
//
// Its cells one under another at the full width, in the reading order
// desktop's keyboard walks (a Layout's strips column by column), each in a
// bare CellFrame (../../cellframe): no gutters, no grips, no strips, no `/`
// menu, no box select, no drag or resize. The phone reads and uses a plane,
// it does not lay one out.
//
// Edit is reached through sheets (every menu is a kit menu, drawn as a
// bottom sheet on the phone). The slot's header + (../../mobile/MobileSlot.tsx,
// shown while `usePlaneAdds` says so) opens the add menu (./AddCellMenu.tsx),
// which adds at the end, through the arrangement's add (../writes.ts).
// Editing cells (../../mobile/plane/editing.ts), a tap on a cell opens its
// options (../../mobile/plane/CellMenu.tsx) with its facts, View source and
// Delete. Only the plane on screen (the slot host's `active`) is edited or
// added to. The List window, Scrollbar and Screen drive the screen's own
// scroller as they drive desktop's slot.

import type { Path } from "@nustackdev/ui-core";
import { pathKey, useProps } from "@nustackdev/ui-kit";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mobilePlaneEmpty } from "../../design";
import { CellMenu, openSource, SourceScreen } from "../../mobile/plane/CellMenu";
import { useEditing } from "../../mobile/plane/editing";
import { MobileCell } from "../../mobile/plane/MobileCell";
import { deletedCells } from "../../refs/toast";
import { uiPath } from "../../slot/address";
import { Fallback } from "../../slot/Fallback";
import { useCellSpecs } from "../../slot/stage";
import { createToken, onCreated } from "../../space/create";
import { restartNode } from "../../space/ref";
import { usePlaneCells } from "../cells";
import { affordances, moreLines, PROTOCOL_FALLBACK, usePlaneRef } from "../face";
import { readingOrder } from "../layout/model";
import { coercePlane, readable } from "../ref";
import type { CellSpec } from "../types";
import { AddCellMenu } from "./AddCellMenu";

/** What the slot around the PlaneRef of `plane` in `slot` offers: its header's +, the menu's Edit cells. */
export function usePlaneOffers(
	shell: Path,
	slot: string,
	plane: string,
): { adds: boolean; cells: boolean } {
	const key = pathKey(shell);
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const at = useMemo(() => uiPath(shell, slot, plane), [key, slot, plane]);
	const { caps, editable, cells, layout } = useProps(at);
	return useMemo(() => {
		const props = coercePlane({ caps, editable, cells, layout });
		return { adds: affordances(props).editable, cells: props.cells.length > 0 };
	}, [caps, editable, cells, layout]);
}

export function PhonePlane({ path }: { path: Path }) {
	const content = useRef<HTMLDivElement | null>(null);
	const { props, at, host, writes } = usePlaneRef(path, content);
	const cellSpecs = useCellSpecs(at.shell);
	const { editable } = affordances(props);
	const more = moreLines(props);
	const { shell, slot, plane } = at;

	// Deleted here and not yet painted gone by the prog: out of sight meanwhile.
	const [leaving, setLeaving] = useState<string[]>([]);
	const order = useMemo(() => readingOrder(props.layout), [props.layout]);
	const all = usePlaneCells(slot, order);
	const cells = useMemo(() => all.filter((c) => !leaving.includes(c.id)), [all, leaving]);

	// The cell just added comes into view once both its id and the cell are here.
	const added = useRef<string | null>(null);
	const reveal = useCallback(() => {
		const id = added.current;
		const el = id ? content.current?.querySelector(`[data-cell="${CSS.escape(id)}"]`) : null;
		if (!el) return;
		added.current = null;
		el.scrollIntoView({ block: "nearest", behavior: "smooth" });
	}, []);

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
	const byId = useMemo(() => new Map(cells.map((c) => [c.id, c])), [cells]);

	if (!readable(props.protocol)) return <Fallback slot={slot} fallback={PROTOCOL_FALLBACK} />;

	const onAdd = (spec: CellSpec) => {
		const token = createToken();
		onCreated(token, (id) => {
			added.current = id;
			reveal();
		});
		writes.create(token, spec.name, order.at(-1) ?? null, props.layout);
	};
	const onDelete = (id: string) => {
		writes.remove([id]);
		setLeaving((ids) => [...ids, id]);
		deletedCells([id], plane);
	};

	return (
		<div ref={content} data-plane-ref={plane}>
			{more.before}
			{cells.map((cell) => (
				<MobileCell
					key={cell.id}
					shell={shell}
					slot={slot}
					plane={plane}
					cell={cell}
					pressed={pressed === cell.id}
					editing={editing}
					onOptions={() => setPressed(cell.id)}
				/>
			))}
			{more.after}
			{cells.length === 0 ? (
				<p className={mobilePlaneEmpty}>
					{editable ? "No cells yet. Tap + to add one." : "No cells on this plane."}
				</p>
			) : null}
			<CellMenu
				plane={plane}
				slot={slot}
				cell={pressed ? byId.get(pressed) : undefined}
				editable={editable}
				onClose={() => setPressed(null)}
				onRestart={(id) => restartNode(slot, id)}
				onSource={(id) => {
					setSource(id);
					openSource();
				}}
				onDelete={onDelete}
			/>
			{host.active ? <SourceScreen cell={source ? byId.get(source) : undefined} /> : null}
			{editable && host.active ? <AddCellMenu cellSpecs={cellSpecs} onPick={onAdd} /> : null}
		</div>
	);
}
