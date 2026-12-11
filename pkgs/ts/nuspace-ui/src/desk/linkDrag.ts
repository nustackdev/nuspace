// Every link to a plane drags as that plane: one delegated `dragstart` on the
// shell's root (../shell/Shell.tsx, beside the link click rule), desktop only.
//
// A drag that starts on an `a[href]` whose url is this app's and a plane url
// (a permalink `/c/@<id>`, or a path url `/c/<names>`, ../core/router.ts
// `shapeOf`) gets the plane payload a Planes tree row puts on its drag
// (./dnd.ts `writeHref`), with the link's own params. It stays a link too:
// `text/uri-list` and `text/plain` carry its url, as the browser's own link
// drag does, so it still drops as a link outside the app. They are set again
// here, since an editor the link sits in (the kit's markdown, read-only too)
// clears the transfer for its own drag first. A path url not resolved yet travels as its
// href, resolved by the drop (dnd `writeHref`). The image is the sidebar
// rows' chip, of the link's text; a link with no text keeps the browser's.
// What it means on landing is the one drag table: a plane on screen moves,
// one that is not opens (dnd).
//
// Left alone, as a plain link or text drag:
//
//   another site's link, or no plane url (a desk or item url, a hash)
//   a link in an editable region or a field: it is for editing
//   a link under an explicit `draggable` attribute: "false" says no drag
//   as a plane, "true" a source of its own (a sidebar row, a pane header,
//   a tray item) that writes its own payload
//   a drag of a text selection: its source is a text node, not the link
//
// A click is never touched: the browser tells a drag from a click, and the
// click rule (../core/open.ts `openRule`) hears clicks only.

import { sameOrigin } from "@nustackdev/ui-kit";
import { type RefObject, useEffect } from "react";
import { endDrag, writeHref } from "./dnd";
import { setChipImage } from "./drag";

/** Where a link is for editing, not following. */
const EDITABLE = "[contenteditable]:not([contenteditable='false']), input, textarea";

/** The plane link a drag starting on `target` drags, inside `root`. Null for one left alone. */
export function draggedLink(target: EventTarget | null, root: Element): HTMLAnchorElement | null {
	// A selection's drag starts on its text node, a link's on the link.
	if (!(target instanceof Element)) return null;
	const a = target.closest("a[href]");
	if (!(a instanceof HTMLAnchorElement) || !root.contains(a)) return null;
	const owner = target.closest("[draggable]");
	if (owner && root.contains(owner)) return null;
	if (a.isContentEditable || a.closest(EDITABLE)) return null;
	return sameOrigin(a.getAttribute("href") ?? "") ? a : null;
}

/** The app's form of `a`'s href: path, query and hash (a hash is no plane url). */
function appHref(a: HTMLAnchorElement): string {
	const url = new URL(a.href);
	return url.pathname + url.search + url.hash;
}

/**
 * Drag every plane link under `root` as its plane (see the top). Returns the
 * cleanup.
 */
export function catchLinkDrags(root: HTMLElement): () => void {
	let mine = false;
	const onDragStart = (e: DragEvent) => {
		const a = e.dataTransfer ? draggedLink(e.target, root) : null;
		if (!a || !e.dataTransfer) return;
		if (!writeHref(e.dataTransfer, appHref(a))) return;
		mine = true;
		e.dataTransfer.setData("text/uri-list", a.href);
		e.dataTransfer.setData("text/plain", a.href);
		// The browser's link drag allows copy and link; the app's drops move.
		e.dataTransfer.effectAllowed = "all";
		setChipImage(e.dataTransfer, null, a.textContent?.trim() ?? "");
	};
	const onDragEnd = () => {
		if (!mine) return;
		mine = false;
		endDrag();
	};
	root.addEventListener("dragstart", onDragStart);
	root.addEventListener("dragend", onDragEnd);
	return () => {
		root.removeEventListener("dragstart", onDragStart);
		root.removeEventListener("dragend", onDragEnd);
	};
}

/** `catchLinkDrags` on the element `ref` holds, while mounted. */
export function useLinkDrags(ref: RefObject<HTMLElement | null>): void {
	useEffect(() => {
		const el = ref.current;
		return el ? catchLinkDrags(el) : undefined;
	}, [ref]);
}
