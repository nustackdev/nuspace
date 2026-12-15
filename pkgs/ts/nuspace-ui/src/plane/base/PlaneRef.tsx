// The PlaneRef, desktop's face: the whole plane in its slot, drawn from the
// props its prog paints (./ref.ts, names in ./wire.ts). Registered for the
// wire type `Plane` by the desktop shell (../../refs/desktop.ts); the phone
// registers its own face (../phone/PhonePlane.tsx) for the same node.
//
// The slot hosts it (../../slot/PlaneBody.tsx) under the header the device
// feeds, and hands it what it drives without owning (../../slot/host.ts): the
// slot's scroller, its focus, a press in its body. Its body is the editor
// (./Plane.tsx), every shown id in its CellFrame.
//
// The categories turn their parts on through their switches (`canOf` in
// ./ref.ts):
//
//   Arrangement  how the cells draw (List one per row, Layout rows and
//                strips), and while enabled the drag, the keyboard move,
//                and for Layout drops beside a cell and strip resize
//   Membership   add: input lines, `+`, the `/` menu (append only at the
//                end while the arrangement is off); remove: delete
//   Viewport     the scroll and size reports and reads (commands always
//                apply); a List keeps the view as ids land above
//   View         width, frame, the bottom gutter
//
// A prog speaking a protocol major this build does not know gets the slot's
// `protocol` fallback in place of a guess.

import type { Path } from "@nustackdev/ui-core";
import { useRef } from "react";
import { Fallback } from "../../slot/Fallback";
import { useCellSpecs } from "../../slot/stage";
import { PROTOCOL_FALLBACK, usePlaneRef } from "./face";
import { Plane } from "./Plane";
import { readable } from "./ref";

export function PlaneRef({ path }: { path: Path }) {
	const content = useRef<HTMLDivElement | null>(null);
	const { props, can, at, host, writes, ids, rows } = usePlaneRef(path, content);
	const cellSpecs = useCellSpecs(at.shell);

	if (!readable(props.protocol)) return <Fallback slot={at.slot} fallback={PROTOCOL_FALLBACK} />;
	return (
		<div ref={content} data-plane-ref={at.plane}>
			<Plane
				shell={at.shell}
				slot={at.slot}
				planeId={at.plane}
				kind={props.arrangement.kind}
				ids={ids}
				layout={rows}
				cellSpecs={cellSpecs}
				can={can}
				width={props.view.width}
				frame={props.view.frame}
				gutter={props.view.gutter}
				writes={writes}
				handleRef={host.handle}
				focused={host.focused}
			/>
		</div>
	);
}
