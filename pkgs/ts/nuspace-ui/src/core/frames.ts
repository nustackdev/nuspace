// What waits for the frame after this one. A clear says that nothing is there
// only once the next frame brought nothing either.

/** Registered while the frame that lands now is worked on, and before that. */
let fresh: (() => void)[] = [];
let due: (() => void)[] = [];

/** Call `then` once the next frame has landed. */
export function afterNextFrame(then: () => void): void {
	fresh.push(then);
}

/** A frame has landed. For whoever dispatches them (./connection.ts). */
export function landed(): void {
	const now = due;
	due = fresh;
	fresh = [];
	for (const then of now) then();
}
