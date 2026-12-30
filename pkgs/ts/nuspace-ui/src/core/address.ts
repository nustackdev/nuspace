// The address and the server: which Cell a path names is asked for, and the
// address says the path of the Cell on the stage, also when that is renamed or
// moved. What is known and what it means is ./router.ts.

import { History, useEntry } from "@nustackdev/ui-kit";
import { useEffect } from "react";
import { useListening } from "./openList";
import { usePlace } from "./place";
import {
	deskHref,
	forgetLast,
	forgetNowhere,
	setFound,
	shapeOf,
	showPath,
	useRoute,
} from "./router";
import { ADDRESS_FOUND, type AddressFound, emitViewers, ROOT, register, TYPES } from "./wire";

register(TYPES.viewers, {
	handlers: {
		[ADDRESS_FOUND]: (_ctx, payload) => {
			const { address, cell } = payload as AddressFound;
			setFound(address, cell);
		},
	},
});

/** Keep the two in step. Mount it once. */
export function useAddress(): void {
	const listening = useListening();
	const route = useRoute();
	const { url, path } = useEntry();
	const cell = route.kind === "solo" ? route.cell : "";
	const place = usePlace(cell);

	// Also for a Cell that is gone: another one may be there by now.
	const shape = shapeOf(path);
	const unsure = route.kind === "pending" || place.missing;
	const address = unsure && "address" in shape ? shape.address : "";
	useEffect(() => {
		if (!listening) forgetNowhere();
		else if (address) emitViewers("address.find", { address });
	}, [listening, address]);

	// That of a desk is that of its first item.
	const item = route.kind === "item" ? deskHref(route.desk, route.item.id) : "";
	// biome-ignore lint/correctness/useExhaustiveDependencies: again when the address moves, as it may be that of the desk.
	useEffect(() => {
		if (item) History.replace(item);
	}, [item, url]);

	useEffect(() => {
		if (place.missing) forgetLast(cell);
	}, [place.missing, cell]);

	// The root has no name, and nothing is above it.
	const names = cell === ROOT ? [] : [...place.trail.map((above) => above.name), place.name];
	const spelled = place.path ? JSON.stringify(names) : "";
	// biome-ignore lint/correctness/useExhaustiveDependencies: again when the address moves, as a link by id is to be spelled too.
	useEffect(() => {
		if (spelled) showPath(cell, JSON.parse(spelled));
	}, [cell, spelled, url]);
}
