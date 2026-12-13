// What a create made, heard by the browser: a SpaceRef `create` (./ref.ts),
// answered on the toast ref, or a PlaneRef `membership.add`, answered by its
// `membership.added` command.
//
// The browser never mints node ids. A create (`plane.create`, `cell.create`)
// goes with a throwaway token, and the server answers on the tab's toast ref
// (../refs/toast.ts) with `{op: "created", token, id, name}`. Whoever sent the
// create registers a callback under its token here and does then what needs
// the new id: route to the plane, focus the cell. An empty id (a dedup install
// that made nothing) calls nothing.

/** Callbacks by token, each called once. */
const waiting = new Map<string, (id: string, name: string) => void>();

let seq = 0;

/** A throwaway token for one create. Not an id: the server mints that. */
export function createToken(): string {
	return `t${++seq}-${Math.random().toString(36).slice(2, 10)}`;
}

/** Call `then` with what the create sent under `token` made. */
export function onCreated(token: string, then: (id: string, name: string) => void): void {
	waiting.set(token, then);
}

/** The server answered `token`: its callback runs, once. */
export function created(token: string, id: string, name: string): void {
	const then = waiting.get(token);
	waiting.delete(token);
	if (then && id) then(id, name);
}
