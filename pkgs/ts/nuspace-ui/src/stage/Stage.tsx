// The stage: what the address says (../core/router.ts), one Cell or an item
// of a desk, or why there is nothing to show.

import { useListening } from "../core/openList";
import { useRoute } from "../core/router";
import { Desk } from "../desk/Desk";
import { Solo } from "../solo/Solo";
import { Booting, Missing, NoPages } from "../viewer/Fallback";
import { Frame } from "../viewer/Frame";

export function Stage() {
	const listening = useListening();
	const route = useRoute();
	if (!listening || route.kind === "pending")
		return (
			<Frame>
				<Booting />
			</Frame>
		);
	if (route.kind === "solo") return <Solo cell={route.cell} />;
	if (route.kind === "missing")
		return <Frame>{route.address === "/" ? <NoPages /> : <Missing />}</Frame>;
	return <Desk route={route} />;
}
