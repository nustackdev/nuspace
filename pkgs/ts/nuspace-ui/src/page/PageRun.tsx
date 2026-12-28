// The node of a Run of a Page (../core/wire.ts): the editor over the Blocks
// the Page puts on it. Whoever draws the node (../solo/Solo.tsx) brings the
// pane around it, and says so while the Page starts and when it failed.

import type { Path } from "@nustackdev/ui-core";
import { added } from "../core/answers";
import { BLOCK_ADDED, register, TYPES } from "../core/wire";
import { Page } from "./Page";
import { usePageRows } from "./ref";

function PageRun({ path }: { path: Path }) {
	const ids = usePageRows(path);
	return ids ? <Page path={path} ids={ids} /> : null;
}

register(TYPES.pageRun, { component: PageRun, handlers: { [BLOCK_ADDED]: added } });
