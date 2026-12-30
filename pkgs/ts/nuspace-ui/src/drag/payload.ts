// What a drag carries, under a type of its own on the `DataTransfer`, so no
// other drop takes it. While it is on its way a browser tells only the type;
// what is in it can be read as it drops.

/** A Cell, and the params it opens with. */
export type Link = { cell: string; params: Record<string, string> };

/** A link to a Cell, from its row in the sidebar. */
export const LINK_MIME = "application/x-nuspace-link";

/** Put a link on a drag. */
export function writeLink(data: DataTransfer, link: Link): void {
	data.effectAllowed = "move";
	data.setData(LINK_MIME, JSON.stringify(link));
}
