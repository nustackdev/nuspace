// Which planes the viewer shows, and the one report of them to the server.
//
// A plane is shown when the stage shows it (the router's routes, in
// order) or when its tray pane is open over it: a shut tray, a chip
// in the bar, shows nothing. `planes.open` ships them all in one list, the stage
// first, then the open trays the stage does not show, each with the params it is
// shown with. The server ships exactly those panes.
//
// `useShownPlanes` runs the report: every time the list or a params changes,
// and once on load, an empty list included, so the server stops shipping a
// Plane nobody has open. Panes that closed go first, node and cell ui, and a
// reopened plane's cell ui is cleared, so nothing it draws predates the ask
// (./viewer.ts `settlePanes`). One way: the server writes the params, and a
// cell that follows them reads them again (`nuspace.ui.on_params`); nothing
// runs again. A focus move changes neither, so it sends nothing.
//
// Desktop's canvas (../main/Desk.tsx) and the phone viewer
// (../mobile/Viewer.tsx) both run it. The decision is `shownPlanes`, pure;
// the hook only feeds it the router and the tray store (../tray/store.ts).

import type { Path } from "@nustackdev/ui-core";
import { pathKey } from "@nustackdev/ui-kit";
import { useCallback, useEffect } from "react";
import type { ViewerOps } from "../plane/ops";
import { useOpenTrays } from "../tray/store";
import { type Params, paramsOf, useRoutes } from "./router";
import { settlePanes } from "./viewer";
import { notifyOp } from "./wire";

/** A plane in the tray and the params it is shown with. */
export type TrayPlane = { plane: string; params: Params };

/** What `planes.open` says. */
export type ShownPlanes = ViewerOps["planes.open"];

/**
 * Every plane shown: the stage's in order, then each open tray the stage does not
 * show, in the order given. Params per plane: the stage's for a plane the stage shows.
 */
export function shownPlanes(
	stage: readonly string[],
	stageParams: Readonly<Record<string, Params>>,
	trays: readonly TrayPlane[],
): ShownPlanes {
	const plane_ids: string[] = [];
	const params: Record<string, Params> = {};
	for (const id of stage) {
		if (id in params) continue;
		plane_ids.push(id);
		params[id] = stageParams[id] ?? {};
	}
	for (const f of trays) {
		if (f.plane in params) continue;
		plane_ids.push(f.plane);
		params[f.plane] = f.params;
	}
	return { plane_ids, params };
}

/** Report the shown planes to the viewer at `viewerPath` whenever they change. */
export function useShownPlanes(viewerPath: Path): void {
	const routes = useRoutes();
	const trays = useOpenTrays();
	const shown = shownPlanes(
		routes,
		Object.fromEntries(routes.map((id) => [id, paramsOf(id)])),
		trays,
	);
	// The list with its params, as a key: the effect runs when it changes.
	const shownKey = JSON.stringify(shown.plane_ids.map((id) => [id, shown.params[id]]));
	const key = pathKey(viewerPath);

	// The viewer's one op. The op name is the tail of the wire path, not a key
	// in the payload.
	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	const open = useCallback(
		(args: ShownPlanes) => notifyOp<ViewerOps, "planes.open">(viewerPath, "planes.open", args),
		[key],
	);

	// biome-ignore lint/correctness/useExhaustiveDependencies: the shown planes are compared by their key.
	useEffect(() => {
		settlePanes(viewerPath, shown.plane_ids);
		open(shown);
	}, [shownKey, open]);
}
