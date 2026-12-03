// Which planes the viewer shows, and the one report of them to the server.
//
// A plane is shown when the main surface shows it (the router's routes, in
// order) or when its floating window is open over it: a shut float, a chip
// in the bar, shows nothing. `planes.open` ships them all in one list, main
// first, then the open floats main does not show, each with the params it is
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
// the hook only feeds it the router and the float store (../float/store.ts).

import type { Path } from "@nustackdev/ui-core";
import { pathKey } from "@nustackdev/ui-kit";
import { useCallback, useEffect } from "react";
import { useOpenFloats } from "../float/store";
import type { ViewerOps } from "../plane/ops";
import { type Params, paramsOf, useRoutes } from "./router";
import { settlePanes } from "./viewer";
import { notifyOp } from "./wire";

/** A floated plane and the params it is shown with. */
export type FloatedPlane = { plane: string; params: Params };

/** What `planes.open` says. */
export type ShownPlanes = ViewerOps["planes.open"];

/**
 * Every plane shown: main's in order, then each open float main does not
 * show, in the order given. Params per plane: main's for a plane main shows.
 */
export function shownPlanes(
	main: readonly string[],
	mainParams: Readonly<Record<string, Params>>,
	floats: readonly FloatedPlane[],
): ShownPlanes {
	const plane_ids: string[] = [];
	const params: Record<string, Params> = {};
	for (const id of main) {
		if (id in params) continue;
		plane_ids.push(id);
		params[id] = mainParams[id] ?? {};
	}
	for (const f of floats) {
		if (f.plane in params) continue;
		plane_ids.push(f.plane);
		params[f.plane] = f.params;
	}
	return { plane_ids, params };
}

/** Report the shown planes to the viewer at `viewerPath` whenever they change. */
export function useShownPlanes(viewerPath: Path): void {
	const routes = useRoutes();
	const floats = useOpenFloats();
	const shown = shownPlanes(
		routes,
		Object.fromEntries(routes.map((id) => [id, paramsOf(id)])),
		floats,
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
