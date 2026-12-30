// The node of a Run of a Page (../core/wire.ts): the editor over the Blocks
// the Page puts on it. The Viewer (../viewer/Viewer.tsx) brings the frame around
// it, and says so while the Page starts and when it failed.

import type { Path } from "@nustackdev/ui-core";
import { memo } from "react";
import { register, TYPES } from "../core/wire";
import { Page } from "./Page";
import { pageEntry, usePageRows } from "./ref";

// Not again for each scroll that is kept on the node.
const Editor = memo(Page);

function PageRun({ path }: { path: Path }) {
	const layout = usePageRows(path);
	return layout ? <Editor path={path} layout={layout} /> : null;
}

register(TYPES.pageRun, pageEntry(PageRun));
