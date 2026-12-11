// Test helpers: a link's drag as the browser starts it, through the shell's
// listener (./linkDrag.ts), and what it leaves on the transfer.

import { PLANE_MIME } from "./dnd";
import { catchLinkDrags } from "./linkDrag";

/** What a drag start left on its transfer: the data by type, the effect, the image set. */
export type Started = {
	data: Record<string, string>;
	effectAllowed: string;
	image: Element | null;
};

/**
 * Fire a `dragstart` on `target` as a browser does for a link: the link's own
 * `text/uri-list` and `text/plain` already on it.
 */
export function fireDragStart(target: Node, uri = ""): Started {
	const started: Started = {
		data: uri ? { "text/uri-list": uri, "text/plain": uri } : {},
		effectAllowed: "copyLink",
		image: null,
	};
	const event = new Event("dragstart", { bubbles: true, cancelable: true });
	const transfer = {
		get types() {
			return Object.keys(started.data);
		},
		setData: (t: string, v: string) => {
			started.data[t] = v;
		},
		getData: (t: string) => started.data[t] ?? "",
		clearData: () => {
			started.data = {};
		},
		files: [],
		setDragImage: (el: Element) => {
			started.image = el;
		},
		get effectAllowed() {
			return started.effectAllowed;
		},
		set effectAllowed(v: string) {
			started.effectAllowed = v;
		},
		dropEffect: "none",
	};
	Object.assign(event, { dataTransfer: transfer });
	target.dispatchEvent(event);
	return started;
}

/**
 * Drag a plain `<a href>` to `href`, in content under the shell's listener:
 * the plane payload it puts on the drag, "" for none.
 */
export function dragLink(href: string, text = "Linked"): string {
	const content = document.createElement("div");
	const a = document.createElement("a");
	a.href = href;
	a.textContent = text;
	content.append(a);
	document.body.append(content);
	const off = catchLinkDrags(content);
	try {
		return fireDragStart(a, a.href).data[PLANE_MIME] ?? "";
	} finally {
		off();
		content.remove();
	}
}
