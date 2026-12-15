// A plane in jsdom with fake markdown editors: the harness the plane's tests share.
//
// An editor is a fake `MarkdownHandle` registered with the kit at the cell's
// address, as a MarkdownRef would: the plane never sees an editor's DOM,
// only the handle and the intents it reports, which a test says by hand
// (`say`). Everything else is the real plane: its editor state on its Slot
// node, its CellFrames fed off the space store, its input lines, its menu,
// and the events it sends. Every event the socket would carry (SpaceRef's
// core ops, the PlaneRef's own) is heard by `notify` as `(event, fields)`,
// SpaceRef's `shown` left out.
//
// Import it from a test file and the setup and teardown come with it.

import type { Path } from "@nustackdev/ui-core";
import { OPS, type TreeFrame } from "@nustackdev/ui-core";
import {
	type IntentListener,
	type MarkdownHandle,
	type MarkdownIntent,
	pathKey,
	register,
	registerMarkdown,
	TooltipProvider,
	tree,
	unbatch,
} from "@nustackdev/ui-kit";
import { act, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, vi } from "vitest";
import { ensureNode } from "../../core/lists";
import { applyToastWrite } from "../../refs/toast";
import { slotPath, uiPath } from "../../slot/address";
import { watches } from "../../space/store";
import { mountSpace, seedNodes, seedRun } from "../../space/testing";
import { plainLayout, readingOrder } from "../arrangement/layout/model";
import type { Sugar } from "../cells/sugar";
import type { PlaneHandle } from "./api";
import type { TitleIntent } from "./intents";
import { Plane } from "./Plane";
import { canOf } from "./ref";
import { readEditor } from "./state";
import type { Cell, CellSpec, LayoutRow } from "./types";
import { type Arrangement, planeWrites } from "./writes";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
// The slash menu's popover sizes itself with a ResizeObserver, which jsdom
// lacks, and jsdom lays nothing out.
globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;
Element.prototype.scrollIntoView = () => {};
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => new DOMRect();

/** The ShellRef node the plane's slot hangs under. */
export const SHELL = ["shell"];
/** The slot the plane under test is drawn in; in v0 its id is the plane's. */
export const SLOT_ID = "p1";
/** The Slot node: the plane's editor state lives here. */
export const SLOT = slotPath(SHELL, SLOT_ID);
/** The run the slot draws: its cells' status is their exec in it. */
export const RUN = "r1";
/** The PlaneRef node the plane's events go out on. */
export const PLANE = uiPath(SHELL, SLOT_ID, RUN, "p1");

/** A prose spec, installed but no class default. */
export const PLAIN: CellSpec[] = [
	{ name: "program", label: "Program" },
	{ name: "text", label: "Text" },
];
/** The same, with the text spec the prose default. */
export const WITH_DEFAULT: CellSpec[] = [
	{ name: "program", label: "Program" },
	{ name: "text", label: "Text", tags: ["default-for-prose"] },
];

export let host: HTMLDivElement;
export let root: Root;
export const notify = vi.fn();
export const onTitle = vi.fn();
export const handle: { current: PlaneHandle | null } = { current: null };

/** Feed `cells` to the space store as the device would once held: each node, and its exec in the slot's run. */
export function feed(cells: Cell[]) {
	act(() => {
		ensureNode(SLOT);
		tree.setProps(SLOT, { drawn: RUN });
		seedNodes(
			cells.map((c) => ({
				id: c.id,
				kind: "cell",
				name: c.name,
				parent: "p1",
				classes: c.classes,
				source: c.source,
				draws: c.draws,
			})),
		);
		for (const c of cells) seedRun(RUN, c.id, c.status.state, c.status.error ?? "");
	});
}

/** Every switch off: no drag, no add, no remove. */
export const OFF = { enabled: false, add: false, remove: false } as const;

export function render(
	cells: Cell[],
	{
		specs = PLAIN,
		enabled = true,
		add = true,
		remove = true,
		gutter = true,
		sugars = [],
		title = true,
		focused = false,
		layout,
		arrangement = "layout",
	}: {
		specs?: CellSpec[];
		/** `arrangement.enabled`. */
		enabled?: boolean;
		/** `membership.add.enabled`. */
		add?: boolean;
		/** `membership.remove.enabled`. */
		remove?: boolean;
		/** `view.gutter`. */
		gutter?: boolean;
		sugars?: Sugar[];
		title?: boolean;
		focused?: boolean;
		/** How the cells draw; left out, one per row. */
		layout?: LayoutRow[];
		/** Which arrangement the prog names: Layout unless a test says List. */
		arrangement?: Arrangement;
	} = {},
) {
	feed(cells);
	const rows = layout ?? plainLayout(cells);
	const can = canOf({
		protocol: 3,
		arrangement: { kind: arrangement, enabled, rows: [], lazy: false },
		membership: { add, remove },
		viewport: { scroll: false, screen: false, virtualize: false },
		view: { width: "doc", frame: "full", gutter },
	});
	act(() => {
		root.render(
			<TooltipProvider>
				<Plane
					shell={SHELL}
					slot={SLOT_ID}
					planeId="p1"
					kind={arrangement}
					ids={readingOrder(rows)}
					layout={rows}
					cellSpecs={specs}
					can={can}
					width="doc"
					gutter={gutter}
					writes={planeWrites(PLANE, "p1", arrangement)}
					handleRef={handle}
					onTitle={title ? onTitle : undefined}
					focused={focused}
					sugars={sugars}
				/>
			</TooltipProvider>,
		);
	});
}

export function cell(id: string, classes: string[] = ["prose"], error: string | null = null): Cell {
	return {
		id,
		name: id,
		source: "",
		draws: null,
		classes,
		status: { cell_id: id, state: error ? "failed" : "running", error },
	};
}

/**
 * A markdown editor's handle as the kit hands one over: commands spied,
 * intents said by hand. The kit hands out a handle only while its editor is
 * editable, so a fake is always one that takes commands. `saved` answers at once, as the kit's
 * does with nothing unsaved; `hold()` makes it wait for `stored()`, the read
 * coming back from Nu, or `lose()`, the editor or its node gone first.
 */
export function fakeDoc(blank = true) {
	const listeners = new Set<IntentListener>();
	const waiting: { fn: () => void; lost?: () => void }[] = [];
	const store = { held: false };
	const doc: MarkdownHandle = {
		focus: vi.fn(),
		blank: vi.fn(() => blank),
		markdown: vi.fn(() => ""),
		tail: vi.fn(() => ""),
		split: vi.fn(() => ""),
		cut: vi.fn(() => ({ tail: "", keep: vi.fn(), undo: vi.fn() })),
		append: vi.fn(),
		type: vi.fn(),
		commit: vi.fn(),
		hint: vi.fn(),
		saved: vi.fn((fn: () => void, lost?: () => void) => {
			if (!store.held) {
				fn();
				return () => {};
			}
			const w = { fn, lost };
			waiting.push(w);
			return () => {
				const i = waiting.indexOf(w);
				if (i >= 0) waiting.splice(i, 1);
			};
		}),
		onIntent(fn) {
			listeners.add(fn);
			return () => {
				listeners.delete(fn);
			};
		},
	};
	/** Report an intent, as the editor's intents plugin would. True when the host acted. */
	const say = (i: MarkdownIntent) => {
		let acted = false;
		act(() => {
			for (const fn of listeners) if (fn(i)) acted = true;
		});
		return acted;
	};
	/** `saved` waits from here on, until the store answers. */
	const hold = () => {
		store.held = true;
	};
	/** The store read the latest text back: what waited for it runs. */
	const stored = () => {
		store.held = false;
		act(() => {
			for (const w of waiting.splice(0)) w.fn();
		});
	};
	/** Gone before the store answered: what waited hears `lost` instead. */
	const lose = () => {
		store.held = false;
		act(() => {
			for (const w of waiting.splice(0)) w.lost?.();
		});
	};
	return { doc, say, listeners, hold, stored, lose };
}

export const leaves: (() => void)[] = [];

/** An editable markdown editor at `path` with `handle`, as a MarkdownRef registers one. Returns the leave. */
export function registerEditable(path: Path, handle: MarkdownHandle): () => void {
	const reg = registerMarkdown(path);
	reg.editable(handle);
	return () => reg.leave();
}

/** Register `d` as cell `id`'s editor, at the path a MarkdownRef inside it would. */
export function mountDoc<D extends ReturnType<typeof fakeDoc>>(id: string, given?: D): D {
	const d = given ?? (fakeDoc() as D);
	act(() => {
		leaves.push(registerEditable([...uiPath(SHELL, SLOT_ID, RUN, id), "text"], d.doc));
	});
	return d;
}

/**
 * A markdown editor drawn the way a program opens one, in two frames:
 * mounted read-only first (there, no handle: it takes no commands yet),
 * then open for editing (`mountDoc` registers its handle, later).
 */
register("TestPresent", {
	component: ({ path }: { path: string[] }) => {
		// biome-ignore lint/correctness/useExhaustiveDependencies: path is compared by value, as a MarkdownRef's.
		useEffect(() => {
			const reg = registerMarkdown(path);
			return () => reg.leave();
		}, [pathKey(path)]);
		return <div />;
	},
});

/** The first frame: cell `id` draws a markdown editor, read-only for now. */
export const drawReadOnly = (id: string) => draw(id, "TestPresent");

/** What cell `id` draws goes away, editor and all. */
export function undraw(id: string) {
	act(() => {
		tree.remove([...uiPath(SHELL, SLOT_ID, RUN, id), "view"]);
	});
}

/** The program's first write: a view node of `type` under the cell. */
export async function draw(id: string, type: string) {
	await act(async () => {
		tree.write([[SHELL[0]], ["ui"], [SLOT_ID], [RUN], [id], ["view", type]], {});
	});
}

export function press(el: Element, key: string, init: KeyboardEventInit = {}) {
	act(() => {
		el.dispatchEvent(
			new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init }),
		);
	});
}

/** Type into a field the way React hears it: native setter, then `input`. */
export function typeInto(el: HTMLInputElement, value: string) {
	const proto = Object.getPrototypeOf(el);
	act(() => {
		Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(el, value);
		el.dispatchEvent(new Event("input", { bubbles: true }));
	});
}

export const lines = () => [
	...host.querySelectorAll<HTMLInputElement>("input[aria-label='New cell']"),
];
export const endLine = () => lines().at(-1) as HTMLInputElement;
export const planeRoot = () => endLine().parentElement?.parentElement as HTMLElement;
export const row = (id: string) =>
	host.querySelector<HTMLElement>(`[data-cell="${id}"]`) as HTMLElement;
export const menu = () => document.querySelector("[role='listbox'][aria-label='Insert a cell']");
export const selected = () => readEditor(SLOT).selected;
/** Every event sent, as `[event, what it names]`: the ids of a remove, the id of anything else. */
export const ops = () => notify.mock.calls.map(([op, args]) => [op, args.ids ?? args.id]);

/**
 * An `add`'s fields with where its rows put the new cell, read as the cell
 * before it in reading order (`after`), or the one after it when it comes
 * first (`before`): what a test of where a create lands checks.
 */
export function createdAt(args: Record<string, unknown>): Record<string, unknown> {
	const order = readingOrder((args.at as LayoutRow[] | undefined) ?? []);
	const at = order.indexOf(String(args.token));
	if (at > 0) return { ...args, after: order[at - 1] };
	if (at === 0 && order.length > 1) return { ...args, before: order[1] };
	return args;
}

let answered = 0;

/** The server's answer to a create: `created` under its token with a new id, returned. */
export function answer(args: Record<string, unknown>, id = `made-${++answered}`): string {
	act(() => applyToastWrite({ op: "created", token: args.token, id, name: id }));
	return id;
}

export const title = (i: TitleIntent) => {
	let acted = false;
	act(() => {
		acted = handle.current?.title(i) ?? false;
	});
	return acted;
};

/** Every notify the socket would carry, to `notify`, SpaceRef's `shown` left out. */
function hear(frame: TreeFrame) {
	for (const f of unbatch([frame])) {
		if (f.op !== OPS.notify) continue;
		const { event, ...fields } = f.payload as Record<string, unknown>;
		if (event !== "shown") notify(event, fields);
	}
}

beforeEach(() => {
	mountSpace();
	tree.write([[SHELL[0]], ["slots"], [SLOT_ID, "SlotRef"]], {});
	tree.setSender(hear);
	tree.setWatchAll(true);
	host = document.createElement("div");
	document.body.appendChild(host);
	root = createRoot(host);
	notify.mockClear();
	onTitle.mockClear();
});

afterEach(() => {
	act(() => {
		for (const leave of leaves.splice(0)) leave();
		root.unmount();
	});
	host.remove();
	tree.remove(SHELL);
	tree.remove(["space"]);
	watches.reset();
	tree.setSender(null);
	tree.setWatchAll(false);
});
