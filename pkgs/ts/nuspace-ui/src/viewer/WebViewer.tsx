// The web viewer: a plane with UI, drawn through the web driver. Its title
// block on top (icon, title) and its cells under it, in the plane's layout
// (../plane/Plane.tsx).
//
// The title commits a rename and the icon a change through the pane's
// `notify`, both optimistic on the pane's node; the next `set_head`
// confirms them. The title reports its intents to the plane, and the way
// back up from the cells is the title's own heading, which the plane puts
// the caret in.
//
// A plane just made with no name opens with the caret in its title, so it
// is named first. After the plane's own effects, so this wins over its end
// line. Once: a reopen, or one made with a name (a spec's), leaves it.

import { useCallback, useEffect, useRef } from "react";
import { docTitleHead, docTitleLine, docTitleRow } from "../design";
import { patchPaneMeta, patchPaneTitle } from "../pane/state";
import { focusTitle, Title } from "../pane/Title";
import { TitleIcon } from "../pane/TitleIcon";
import { TITLE_FALLBACK } from "../pane/titles";
import { Plane } from "../plane/Plane";
import { takeFresh } from "../sidebar/add";
import type { ViewerProps } from "./Viewer";

export function WebViewer({
	stagePath,
	panePath,
	plane,
	cellSpecs,
	notify,
	handleRef,
	focused,
}: ViewerProps) {
	const width = plane.meta.width;
	const headRef = useRef<HTMLHeadingElement | null>(null);
	const toTitle = useCallback((at: "start" | "end") => {
		if (headRef.current) focusTitle(headRef.current, at);
	}, []);
	const planeId = plane.plane_id;
	// No name given, the server names a plane by its id.
	const untitled = plane.title === "" || plane.title === planeId;
	useEffect(() => {
		if (takeFresh(planeId) && untitled && headRef.current) toTitle("start");
	}, [planeId, untitled, toTitle]);
	const onRename = (title: string) => {
		patchPaneTitle(panePath, title);
		notify("plane.rename", { title });
	};
	const onIcon = (icon: string) => {
		patchPaneMeta(panePath, { icon });
		notify("plane.icon", { icon });
	};

	return (
		<>
			<header className={docTitleHead(width)}>
				<div className={docTitleRow}>
					<div className={docTitleLine}>
						<TitleIcon value={plane.meta.icon} id={planeId} onChange={onIcon} />
						<Title
							value={plane.title}
							placeholder={TITLE_FALLBACK}
							onCommit={onRename}
							onIntent={(i) => handleRef.current?.title(i) ?? false}
							headRef={headRef}
						/>
					</div>
				</div>
			</header>
			<Plane
				stagePath={stagePath}
				panePath={panePath}
				plane={plane}
				cellSpecs={cellSpecs}
				editable={plane.meta.editable}
				width={width}
				notify={notify}
				handleRef={handleRef}
				onTitle={toTitle}
				focused={focused}
			/>
		</>
	);
}
