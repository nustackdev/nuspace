// The New desk row: a click makes an empty desk and goes there. What is dropped
// on it goes on a new desk, as "Open in a new desk" in the menu of a Cell does,
// and a whole strip moves there (../desk/dnd.ts). It is ringed while a drag is
// over it, without a hint, as its label says it already.

import { FolderPlus } from "lucide-react";
import { useEffect, useState } from "react";
import { openNewDesk } from "../core/open";
import { sidebarDropInto } from "../design";
import { dropInNewDesk } from "../desk/dnd";
import { dragKind, readDrag } from "../drag/payload";
import { ActionRow } from "./ActionRow";

/** The key of its row, which no Cell has as its id. */
export const NEW_DESK_KEY = "+desk";

export function NewDesk() {
	const [aimed, setAimed] = useState(false);

	// A drag that is given up over it leaves nothing.
	useEffect(() => {
		const clear = () => setAimed(false);
		document.addEventListener("dragend", clear);
		return () => document.removeEventListener("dragend", clear);
	}, []);

	return (
		<ActionRow
			rowKey={NEW_DESK_KEY}
			label="New desk"
			icon={FolderPlus}
			onClick={() => openNewDesk()}
			className={aimed ? sidebarDropInto : undefined}
			drop={{
				onDragOver: (e) => {
					if (!dragKind(e.dataTransfer.types)) return;
					e.preventDefault();
					e.dataTransfer.dropEffect = "move";
					setAimed(true);
				},
				onDragLeave: (e) => {
					if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setAimed(false);
				},
				onDrop: (e) => {
					const payload = readDrag(e.dataTransfer);
					setAimed(false);
					if (!payload) return;
					e.preventDefault();
					dropInNewDesk(payload);
				},
			}}
		/>
	);
}
