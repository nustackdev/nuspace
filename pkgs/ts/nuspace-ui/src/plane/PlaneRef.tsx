// The PlaneRef, desktop's face: the whole plane in its slot, drawn from the
// props its prog paints (./ref.ts). Registered for the wire type `Plane` by
// the desktop shell (../refs/desktop.ts); the phone registers its own face
// (./phone/PhonePlane.tsx) for the same node.
//
// The slot hosts it (../slot/PlaneBody.tsx) under the header the device
// feeds, and hands it what it drives without owning (../slot/host.ts): the
// slot's scroller, its focus, a press in its body. Its body is the editor
// (./Plane.tsx), every shown id in its CellFrame.
//
// The mixins the prog names in `caps` turn their parts on:
//
//   List or Layout  the arrangement: how the cells draw, the drag, the
//                   keyboard move, and for Layout strips and their resize.
//                   A List's window: a more line at each end that runs on,
//                   near_start and near_end off them, the view kept as ids
//                   land above
//   Edit            add, remove and transfer, the input lines and the menu
//   Scrollbar       the scroll event and read (its commands always apply)
//   Screen          the size event and read
//
// `editable: false` is the lock: every affordance that writes goes, the
// mixins stay. A prog speaking a protocol major this build does not know
// gets the slot's `protocol` fallback in place of a guess.

import type { Path } from "@nustackdev/ui-core";
import { useRef } from "react";
import { Fallback } from "../slot/Fallback";
import { useCellSpecs } from "../slot/stage";
import { affordances, moreLines, PROTOCOL_FALLBACK, usePlaneRef } from "./face";
import { Plane } from "./Plane";
import { readable } from "./ref";

export function PlaneRef({ path }: { path: Path }) {
	const content = useRef<HTMLDivElement | null>(null);
	const { props, at, host, writes } = usePlaneRef(path, content);
	const cellSpecs = useCellSpecs(at.shell);
	const { editable, arrange } = affordances(props);

	if (!readable(props.protocol)) return <Fallback slot={at.slot} fallback={PROTOCOL_FALLBACK} />;
	const more = moreLines(props);
	return (
		<div ref={content} data-plane-ref={at.plane}>
			<Plane
				shell={at.shell}
				slot={at.slot}
				planeId={at.plane}
				ids={props.cells}
				layout={props.layout}
				cellSpecs={cellSpecs}
				editable={editable}
				arrange={arrange}
				width={props.width}
				frame={props.frame}
				writes={writes}
				handleRef={host.handle}
				focused={host.focused}
				header={more.before}
				footer={more.after}
			/>
		</div>
	);
}
