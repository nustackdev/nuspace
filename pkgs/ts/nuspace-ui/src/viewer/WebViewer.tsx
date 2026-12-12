// The web viewer: a plane with UI, drawn through the web driver. Its cells,
// in the plane's layout (../plane/Plane.tsx), and nothing over them: the
// pane's header names the plane, and renames it and changes its icon there
// (../pane/Pane.tsx). Up from the top cell there is nowhere further to go,
// so the plane keeps the keyboard.
//
// A plane whose run is not up (stopped, failed, over) loads no cell: its
// cells are bare rows by name, under the plane's state and a Restart. The
// state is the plane run's, off the info the pane ships live
// (../plane/info.ts). No run yet (nav has not brought one up) says nothing:
// the plane is starting.

import { Alert, AlertDescription, AlertIcon, AlertTitle, Button } from "@nustackdev/ui-kit";
import { RotateCw } from "lucide-react";
import { CELL_STATUS, docStatusTrace } from "../design";
import { usePlaneInfo } from "../pane/state";
import { runState } from "../plane/info";
import { Plane } from "../plane/Plane";
import type { ViewerProps } from "./Viewer";

export function WebViewer({
	stagePath,
	panePath,
	plane,
	cellSpecs,
	notify,
	handleRef,
	focused,
}: ViewerProps) {
	return (
		<>
			<PlaneDown panePath={panePath} onRestart={() => notify("plane.restart", {})} />
			<Plane
				stagePath={stagePath}
				panePath={panePath}
				plane={plane}
				cellSpecs={cellSpecs}
				editable={plane.meta.editable}
				width={plane.meta.width}
				notify={notify}
				handleRef={handleRef}
				focused={focused}
			/>
		</>
	);
}

/** The plane's state and a Restart, while its run is over. Nothing while it starts or runs. */
function PlaneDown({
	panePath,
	onRestart,
}: {
	panePath: ViewerProps["panePath"];
	onRestart: () => void;
}) {
	const run = usePlaneInfo(panePath)?.run;
	if (!run?.id || run.endedAt === null) return null;
	const token = CELL_STATUS[runState(run)];
	return (
		<Alert tone={token.tone} className="mx-auto mt-3 w-full max-w-prose" data-plane-down="">
			<AlertIcon />
			<div className="min-w-0 flex-1">
				<AlertTitle>Plane {token.label.toLowerCase()}</AlertTitle>
				{run.error ? (
					<AlertDescription className={docStatusTrace}>{run.error}</AlertDescription>
				) : (
					<AlertDescription>Its cells are not loaded until it runs again.</AlertDescription>
				)}
			</div>
			<Button size="sm" variant="secondary" onClick={onRestart}>
				<RotateCw />
				Restart
			</Button>
		</Alert>
	);
}
