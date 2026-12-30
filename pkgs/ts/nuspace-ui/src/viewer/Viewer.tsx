// A Viewer: one Cell on the screen, wherever that is. It gets the id of the
// Cell and finds its place (../core/place.ts): a PageRun (../page/PageRun.tsx)
// with its Blocks, or the Cell itself (../cell/Cell.tsx). Around it are the
// frame, the scroller and the header, and in place of it what stands in while
// it can't be drawn: the skeleton until a Page has drawn its rows, the error
// once it failed, or that it isn't in the space.
//
// It never opens anything and never asks where it sits. Whoever places it says
// that the Cell is open (../core/openList.ts), and gives it what closing and
// dragging it do there. Give it the Cell as its key: another one is another Viewer, which
// starts at its top.

import { NodeView } from "@nustackdev/ui-kit";
import type * as React from "react";
import { type Place, usePlace } from "../core/place";
import { Failed, Missing } from "./Fallback";
import { Frame } from "./Frame";
import { PageSkeleton } from "./PageSkeleton";
import { ViewerHeader } from "./ViewerHeader";

export function Viewer({
	cell,
	header = false,
	drag,
	onClose,
}: {
	cell: string;
	/** Whether it has a header of its own. */
	header?: boolean;
	/** What makes its header one that is dragged (../drag/payload.ts). Left out where it stays. */
	drag?: React.HTMLAttributes<HTMLElement>;
	/** Take it away from where it sits. Left out where it can't be. */
	onClose?: () => void;
}) {
	const place = usePlace(cell);
	return (
		<Frame
			cell={cell}
			label={place.name}
			header={
				header ? <ViewerHeader cell={cell} place={place} drag={drag} onClose={onClose} /> : null
			}
		>
			<Body cell={cell} place={place} onClose={onClose} />
		</Frame>
	);
}

function Body({ cell, place, onClose }: { cell: string; place: Place; onClose?: () => void }) {
	const { missing, path, state, error, drawn } = place;
	if (missing) return <Missing onClose={onClose} />;
	if (state === "failed") return <Failed page={cell} error={error} />;
	if (!path || (state === "going" && !drawn)) return <PageSkeleton />;
	return <NodeView path={path} />;
}
