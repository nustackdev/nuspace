// The sidebar op table, browser side. Mirrors
// `nuspace/web/refs/sidebar.py`.
//
// One ref per op: a notify goes to `<sidebar ref>.ops.<name>` and the payload
// carries that op's arguments and nothing else. There is no `op` key, because
// the path already answered that question, and the server binds one arm per
// path rather than branching on a string.
//
// `Ops` is what keeps the two sides in step: the keys are the op names the
// python ref subscribes to, and each value is exactly the field set the
// matching `nuspace.ops` call reads. Add an interaction on one side and this
// file is where the other side fails to compile.
//
// Only what is the sidebar's own: which branches it shows, and the specs
// rescan. Every write to a plane (create, rename, icon, delete, move) is a
// core op and goes through SpaceRef (../space/ref.ts), the same call a slot's
// header or the phone makes.
//
// ## What is NOT here
//
// Opening a Plane. The sidebar opens planes and desk items through the
// router, and which slots are open is a fact about the shell, so `slots.open`
// is ShellRef's (../slot/shown.ts).

/** Every op the sidebar sends, with its argument shape. */
export type Ops = {
	/** The sidebar opened a branch: the server feeds its child planes. The tree is lazy. */
	"plane.expand": { plane_id: string };
	/** The sidebar closed a branch. */
	"plane.collapse": { plane_id: string };
	/** A page more of a branch's child planes; `"space"` is the top. Opens a closed branch with one page. */
	"plane.page": { plane_id: string };
	/**
	 * The Specs section's reload chip: the server scans the installed packages
	 * again and writes `set_registered` back (./state.ts).
	 */
	"specs.reload": Record<string, never>;
};

export { type Anchor, anchorAt } from "../space/ref";

/** Send one op. Threaded down from `Sidebar.tsx` into the sections. */
export type Notify = <K extends keyof Ops>(op: K, args: Ops[K]) => void;
