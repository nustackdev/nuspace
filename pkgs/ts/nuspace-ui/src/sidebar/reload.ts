// The Specs section's reload chip, its state: the desktop title's chip
// (./Specs.tsx `ReloadSpecs`) and the phone's (../mobile/sidebar/MobileSidebar.tsx)
// share it.

import { useEffect, useRef, useState } from "react";
import type { Notify } from "./ops";

/** How long the chip spins at most when no new list comes back, ms. */
const RELOAD_WAIT = 10_000;

/**
 * A rescan of the specs: `reload` asks the server to scan the installed
 * packages again, and `busy` holds until the new list (`registered`, a new
 * array per `set_registered`) lands, or `RELOAD_WAIT` passes.
 */
export function useSpecsReload(
	registered: unknown,
	notify: Notify,
): { busy: boolean; reload: () => void } {
	const [busy, setBusy] = useState(false);
	const was = useRef(registered);
	useEffect(() => {
		if (was.current === registered) return;
		was.current = registered;
		setBusy(false);
	}, [registered]);
	useEffect(() => {
		if (!busy) return;
		const t = window.setTimeout(() => setBusy(false), RELOAD_WAIT);
		return () => window.clearTimeout(t);
	}, [busy]);
	const reload = () => {
		setBusy(true);
		notify("specs.reload", {});
	};
	return { busy, reload };
}
