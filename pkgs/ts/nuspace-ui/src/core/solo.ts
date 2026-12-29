// The Page that fills the stage, put together for whoever draws a part of it:
// the stage, the rail, the title of the window.
//
// `solo` says which one it is, and its PageRun how it looks and does. The
// PageRun comes later than `solo` and goes on a restart, so until it is there
// the look is what the sidebar has for that Page.

import type { Path } from "@nustackdev/ui-core";
import {
	nodeAt,
	useEnumProp,
	useListProp,
	useNodeSelect,
	useProp,
	useStringProp,
} from "@nustackdev/ui-kit";
import { useMemo } from "react";
import { useRuns } from "./runs";
import { type Crumb, type Look, PAGES, pageProp, ROWS, type RunState, SIDEBAR, SOLO } from "./wire";

const NOWHERE: Path = ["\0"];

const STATES: readonly RunState[] = ["going", "ok", "failed"];

export type SoloPage = Look & {
	/** Nothing is known yet: the window is starting, or the socket came back. */
	booting: boolean;
	/** The Page, "" for none. */
	page: string;
	/** The address that leads nowhere, "" for none. Goes before `page`. */
	missing: string;
	/** Where its Run is, null while there is none. */
	path: Path | null;
	/** Whether the Page has drawn its rows. */
	drawn: boolean;
	state: RunState;
	error: string;
	/** The Pages above it, top first. */
	trail: Crumb[];
};

export function useSolo(): SoloPage {
	const booting = useNodeSelect(SOLO, (n) => n?.props.page == null && n?.props.missing == null);
	const page = useStringProp(SOLO, "page");
	const missing = useStringProp(SOLO, "missing");
	const run = useRuns(PAGES).get(page);
	const path = useMemo(() => (run === undefined ? null : [...PAGES, run]), [run]);
	const at = path ?? NOWHERE;
	const listed = useProp<Look | null>(SIDEBAR, pageProp(page), null);
	return {
		booting,
		page,
		missing,
		path,
		drawn: useNodeSelect(at, (n) => Array.isArray(n?.props[ROWS])),
		state: useEnumProp(at, "state", STATES, "going"),
		error: useStringProp(at, "error"),
		name: useStringProp(at, "name", listed?.name),
		icon: useStringProp(at, "icon", listed?.icon),
		trail: useListProp<Crumb>(at, "trail"),
	};
}

/** The Page on the stage now, "" for none. Not a hook: for a handler. */
export function soloPage(): string {
	return String(nodeAt(SOLO)?.props.page ?? "");
}
