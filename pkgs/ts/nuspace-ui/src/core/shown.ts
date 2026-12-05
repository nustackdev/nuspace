// Which planes the viewer shows, and the one report of them to the server.
//
// A plane is shown when the stage shows it (the router's routes, in
// order) or when its tray pane is open over it: a shut tray, a chip
// in the bar, shows nothing. `planes.open` ships them all in one list of pane
// ids, the stage first, then the open trays the stage does not show, each with
// the plane it shows and the params it is shown with. The server ships exactly
// those panes. A stage pane's id comes from its plane through the one seam
// (../pane/id.ts); a tray brings its own (../tray/model.ts), so a plane opened
// again in the tray shows in two panes, each with its own run.
//
// `useShownPlanes` runs the report: every time the list or a params changes,
// and once on load, an empty list included, so the server stops shipping a
// Plane nobody has open. Panes that closed go first, node and cell ui, and a
// reopened pane's cell ui is cleared, so nothing it draws predates the ask
// (./stage.ts `settlePanes`). One way: the server writes the params, and a
// cell that follows them reads them again (`nuspace.ui.on_params`); nothing
// runs again. A focus move changes neither, so it sends nothing.
//
// Desktop's stage (../stage/Stage.tsx) and the phone stage
// (../mobile/Stage.tsx) both run it. The decision is `shownPlanes`, pure;
// the hook only feeds it the router and the tray store (../tray/store.ts).

import type { Path } from "@nustackdev/ui-core";
import { pathKey } from "@nustackdev/ui-kit";
import { useCallback, useEffect } from "react";
import { paneIdOf } from "../pane/id";
import type { ViewerOps } from "../plane/ops";
import { useOpenTrays } from "../tray/store";
import { type Params, paramsOf, useRoutes } from "./router";
import { settlePanes } from "./stage";
import { notifyOp } from "./wire";

/** A tray: its pane's id, the plane it shows and the params it is shown with. */
export type TrayPlane = { pane: string; plane: string; params: Params };

/** What `planes.open` says. */
export type ShownPlanes = ViewerOps["planes.open"];

/**
 * Every plane shown, as panes: the stage's in order, then each open tray the
 * stage does not show, in the order given. Params per pane: the stage's for a
 * plane the stage shows.
 */
export function shownPlanes(
	stage: readonly string[],
	stageParams: Readonly<Record<string, Params>>,
	trays: readonly TrayPlane[],
): ShownPlanes {
	const pane_ids: string[] = [];
	const planes: Record<string, string> = {};
	const params: Record<string, Params> = {};
	const add = (pane: string, plane: string, shownWith: Params) => {
		if (pane in planes) return;
		pane_ids.push(pane);
		planes[pane] = plane;
		params[pane] = shownWith;
	};
	for (const id of stage) add(paneIdOf(id), id, stageParams[id] ?? {});
	for (const f of trays) add(f.pane, f.plane, f.params);
	return { pane_ids, planes, params };
}

/** Report the shown planes to the viewer at `stagePath` whenever they change. */
export function useShownPlanes(stagePath: Path): void {
	const routes = useRoutes();
	const trays = useOpenTrays();
	const shown = shownPlanes(
		routes,
		Object.fromEntries(routes.map((id) => [id, paramsOf(id)])),
		trays,
	);
	// The list with its params, as a key: the effect runs when it changes.
	const shownKey = JSON.stringify(
		shown.pane_ids.map((id) => [id, shown.planes[id], shown.params[id]]),
	);
	const key = pathKey(stagePath);

	// The viewer's one op. The op name is the tail of the wire path, not a key
	// in the payload.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const open = useCallback(
		(args: ShownPlanes) => notifyOp<ViewerOps, "planes.open">(stagePath, "planes.open", args),
		[key],
	);

	// biome-ignore lint/correctness/useExhaustiveDependencies: the shown planes are compared by their key.
	useEffect(() => {
		settlePanes(stagePath, shown.pane_ids);
		open(shown);
	}, [shownKey, open]);
}
