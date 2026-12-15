// Membership remove: cells out of the plane. Whatever the arrangement, a
// SpaceRef `remove`, one commit undone by `restore` (../../refs/toast.ts).
// The plane hides them at once and the server's drop takes them for good
// (../cells/structure/useStructure.ts).

import { removeNodes } from "../../space/ref";

/** Cells out of sight, waiting on their delete (`PlaneApi.withdraw`). */
export type Withdrawal = { remove(): void; restore(): void };

/** Remove `ids` from plane `plane`. Nothing is sent for none. */
export function removeCells(plane: string, ids: readonly string[]): void {
	removeNodes([...ids], plane);
}
