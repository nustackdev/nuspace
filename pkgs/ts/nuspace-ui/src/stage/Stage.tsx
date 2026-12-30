// The stage: what the address says (../core/router.ts), or why there is
// nothing to show.

import { useListening } from "../core/openList";
import { useRoute } from "../core/router";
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
	return <Frame>{route.address === "/" ? <NoPages /> : <Missing />}</Frame>;
}
