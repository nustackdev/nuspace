// Making a desk from the sidebar: the header's `+` menu and the New desk
// row's click. The desk lands named "Untitled", empty or with `first` as its
// first item; its folder opens and the tab goes to it. Renaming it is up to
// the user, from its folder's chip. A plane menu's "Open in a new desk"
// makes its own the same way (../core/open.ts `openInNewDesk`), and so does
// a drop on the New desk row (../desk/dnd.ts `openDropped`).

import { createDesk, knownDesks, openDesk, writeDesks } from "../core/router";
import { type Payload, planNew } from "../desk/dnd";
import { mintDeskId } from "../desk/model";
import { folderKey, setFolded } from "./folders";

/**
 * Make a desk, `first` as its first item when given (written once, with the
 * desk it leaves: ../desk/dnd.ts `planNew`), open its folder and go to it.
 */
export function newDesk(first?: Payload): string {
	const desks = knownDesks();
	const fresh = mintDeskId((x) => !!desks?.[x]);
	const plan = first && desks ? planNew(desks, first, fresh) : null;
	let id = fresh;
	if (plan) writeDesks(plan);
	else id = createDesk();
	setFolded(folderKey(id), false);
	openDesk(id);
	return id;
}
