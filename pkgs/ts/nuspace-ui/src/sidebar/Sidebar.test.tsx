// The sidebar's pieces and its order, rendered in jsdom: the nav section
// through the roles, the section's options, the action row, the Specs, and
// the whole column top to bottom.

import { getNode, OPS, type TreeFrame } from "@nustackdev/ui-core";
import { tree as store, TooltipProvider } from "@nustackdev/ui-kit";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { applyDesksWrite, resetDesks } from "../core/desks";
import { shipDesks } from "../core/desks.testing";
import { setShowDotted } from "../core/dotted";
import { focusedRoute, knownDesks, resetRouter } from "../core/router";
import { heardWatches } from "../core/watched";
import { PLANE_MIME } from "../desk/dnd";
import { send } from "../space/ref";
import { SPACE } from "../space/store";
import { feedTree } from "../space/testing";
import { ActionRow } from "./ActionRow";
import { closeAddPlane } from "./add";
import { SidebarBody } from "./harness";
import { NAV_KEYS, NavSection, NEW_DESK_KEY } from "./NavSection";
import { rolePlanes, useNavShortcuts } from "./nav";
import { Sidebar } from "./Sidebar";
import { SidebarRail } from "./SidebarRail";
import { SidebarSection } from "./SidebarSection";
import { Specs, specGroups, specLines } from "./Specs";
import {
	applySidebarWrite,
	foldBranch,
	foldsNow,
	notePage,
	patchSidebar,
	resetFolds,
} from "./state";
import { visibleRows } from "./tree";
import {
	childrenOf,
	coerceRegistered,
	coerceTree,
	type PlaneTree,
	ROOT_ID,
	withoutDotted,
} from "./types";

vi.mock("../space/ref", async (orig) => ({
	...(await orig<typeof import("../space/ref")>()),
	send: vi.fn(),
}));

/** The sidebar node's own props, and its tree fed into the space store as the server feeds it. */
function seed(path: string[], { tree, loaded: _loaded, ...props }: Record<string, unknown>) {
	store.setProps(path, props);
	if (tree) feedTree(tree as PlaneTree);
}

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

globalThis.ResizeObserver ??= class {
	observe() {}
	unobserve() {}
	disconnect() {}
} as unknown as typeof ResizeObserver;

const ROLES = { home: "p-home", search: "p-search", settings: "p-settings" };

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
	window.history.replaceState({}, "", "/");
	window.localStorage.clear();
	resetRouter();
	resetDesks();
	host = document.createElement("div");
	document.body.append(host);
	root = createRoot(host);
});

afterEach(() => {
	resetFolds();
	act(() => root.unmount());
	host.remove();
	store.remove(SPACE);
	vi.mocked(send).mockClear();
});

function draw(node: React.ReactNode) {
	act(() => {
		root.render(<TooltipProvider>{node}</TooltipProvider>);
	});
}

const rowOf = (key: string) => host.querySelector<HTMLElement>(`[data-key="${key}"]`);

describe("the nav section", () => {
	function Nav({ sel = "" }: { sel?: string }) {
		useNavShortcuts();
		return (
			<SidebarBody keys={NAV_KEYS}>
				<NavSection selKey={sel} />
			</SidebarBody>
		);
	}

	it("draws home, search and settings, untitled, their shortcuts shown, then New desk and New plane", () => {
		draw(<Nav />);
		const rows = [...host.querySelectorAll<HTMLElement>('[role="treeitem"]')];
		expect(rows.map((r) => r.querySelector(".truncate")?.textContent)).toEqual([
			"Home",
			"Search",
			"Settings",
			"New desk",
			"New plane",
		]);
		expect(host.querySelector("h2, h3")).toBeNull();
		for (const r of rows.slice(0, 3)) {
			expect(r.querySelector('[data-slot="shortcut"], kbd')).not.toBeNull();
		}
	});

	it("makes a desk from New desk: empty on a click, of a plane dropped on it", () => {
		act(() => shipDesks(null, {}));
		draw(<Nav />);
		const row = rowOf(NEW_DESK_KEY);
		act(() => row?.click());
		expect(Object.values(knownDesks() ?? {})).toEqual([{ name: "Untitled", items: [] }]);
		const held: Record<string, string> = {
			[PLANE_MIME]: JSON.stringify({ plane: "q", params: {} }),
		};
		const data = {
			types: Object.keys(held),
			getData: (k: string) => held[k] ?? "",
			dropEffect: "",
		};
		const fire = (type: string) => {
			const e = Object.assign(new Event(type, { bubbles: true, cancelable: true }), {
				dataTransfer: data,
			});
			act(() => {
				row?.dispatchEvent(e);
			});
			return e;
		};
		expect(fire("dragover").defaultPrevented).toBe(true);
		expect(row?.className).toContain("ring-doc-drop-line");
		fire("drop");
		expect(row?.className).not.toContain("ring-doc-drop-line");
		const made = Object.values(knownDesks() ?? {}).find((d) => d.items.length);
		expect(made?.items[0]).toMatchObject({ kind: "plane", original: { plane: "q", params: {} } });
	});

	it("links each row to the plane its role points at, not a fixed id", () => {
		draw(<Nav />);
		expect(rowOf("nav:home")?.querySelector("a")).toBeNull();
		act(() => applyDesksWrite(null, { op: "set_roles", roles: ROLES }));
		expect(rowOf("nav:home")?.querySelector("a")?.getAttribute("href")).toBe("/c/@p-home");
		expect(rowOf("nav:search")?.querySelector("a")?.getAttribute("href")).toBe("/c/@p-search");
		expect(rowOf("nav:settings")?.querySelector("a")?.getAttribute("href")).toBe("/c/@p-settings");
	});

	it("selects the row whose plane is focused", () => {
		act(() => applyDesksWrite(null, { op: "set_roles", roles: ROLES }));
		draw(<Nav sel="p-settings" />);
		expect(rowOf("nav:settings")?.getAttribute("aria-selected")).toBe("true");
		expect(rowOf("nav:home")?.getAttribute("aria-selected")).toBe("false");
	});

	it("drags a row's plane as the desk reads it, not only its link's url", () => {
		act(() => applyDesksWrite(null, { op: "set_roles", roles: ROLES }));
		draw(<Nav />);
		const data = new Map<string, string>();
		const e = new Event("dragstart", { bubbles: true, cancelable: true });
		Object.assign(e, {
			dataTransfer: { setData: (k: string, v: string) => data.set(k, v), effectAllowed: "" },
		});
		act(() => {
			rowOf("nav:settings")?.querySelector("a")?.dispatchEvent(e);
		});
		expect(JSON.parse(data.get(PLANE_MIME) ?? "")).toEqual({ plane: "p-settings", params: {} });
	});

	it("opens a role's plane from its key, through the roles", () => {
		draw(<Nav />);
		const press = (init: KeyboardEventInit) =>
			act(() => {
				window.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, ...init }));
			});
		press({ key: ",", metaKey: true });
		expect(window.location.pathname).toBe("/");
		act(() => {
			shipDesks(null, {});
			applyDesksWrite(null, { op: "set_roles", roles: ROLES });
		});
		press({ key: ",", metaKey: true });
		expect(focusedRoute()).toBe("p-settings");
		press({ key: "k", ctrlKey: true });
		expect(focusedRoute()).toBe("p-search");
		press({ key: "H", metaKey: true, shiftKey: true });
		expect(focusedRoute()).toBe("p-home");
	});

	it("leaves the role planes out of the Planes tree, by role", () => {
		const t = coerceTree([
			{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["p-home", "x"] },
			{ id: "p-home", kind: "plane", title: "Home", parent: ROOT_ID, children: ["kid"] },
			{ id: "kid", kind: "plane", title: "Kid", parent: "p-home", children: [] },
			{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: [] },
		]);
		const rows = visibleRows(t, childrenOf(t, ROOT_ID), new Set(), rolePlanes(ROLES));
		expect(rows.map((r) => r.id)).toEqual(["kid", "x"]);
		expect(rolePlanes(null).size).toBe(0);
	});
});

describe("the section", () => {
	it("is only its body with no title", () => {
		draw(
			<SidebarSection id="t" label="Things">
				<span>body</span>
			</SidebarSection>,
		);
		expect(host.querySelector("section")?.getAttribute("aria-label")).toBe("Things");
		expect(host.querySelector("button")).toBeNull();
		expect(host.textContent).toBe("body");
	});

	it("shows a title, a count and its actions", () => {
		draw(
			<SidebarSection id="t" title="Things" count={3} actions={<button type="button">act</button>}>
				<span>body</span>
			</SidebarSection>,
		);
		expect(host.textContent).toBe("Things3actbody");
	});

	it("folds and unfolds from its title, when it folds", () => {
		const onFold = vi.fn();
		const at = (folded: boolean) =>
			draw(
				<SidebarSection id="t" title="Things" folded={folded} onFoldedChange={onFold}>
					<span>body</span>
				</SidebarSection>,
			);
		at(false);
		const title = host.querySelector<HTMLButtonElement>("button[aria-expanded]");
		expect(title?.getAttribute("aria-expanded")).toBe("true");
		act(() => title?.click());
		expect(onFold).toHaveBeenCalledWith(true);
		at(true);
		expect(host.textContent).not.toContain("body");
	});

	it("folds from its title, which opens nothing and is never selected", () => {
		const onFold = vi.fn();
		draw(
			<SidebarSection id="t" title="Desk" folded={false} onFoldedChange={onFold}>
				<span>body</span>
			</SidebarSection>,
		);
		const title = host.querySelector<HTMLButtonElement>("button[aria-expanded]");
		expect(title?.textContent).toBe("Desk");
		expect(title?.hasAttribute("aria-current")).toBe(false);
		expect(title?.parentElement?.className).not.toMatch(/(^|\s)bg-bg-press/);
		act(() => title?.click());
		expect(onFold).toHaveBeenCalledWith(true);
	});
});

describe("the action row", () => {
	it("is a row with a plus, its label and its shortcut, pressed by click or Enter", () => {
		const onClick = vi.fn();
		draw(
			<SidebarBody keys={["new"]}>
				<ActionRow rowKey="new" label="New plane" keys={["mod", "N"]} onClick={onClick} />
			</SidebarBody>,
		);
		const row = rowOf("new");
		expect(row?.getAttribute("role")).toBe("treeitem");
		expect(row?.textContent).toContain("New plane");
		expect(row?.querySelector("svg")).not.toBeNull();
		act(() => row?.click());
		act(() => {
			row?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
		});
		expect(onClick).toHaveBeenCalledTimes(2);
	});
});

describe("the specs", () => {
	const registered = [
		{ name: "nuverse.notes", label: "Notes", group: "", icon: "", description: "" },
		{ name: "nuverse.jobs", label: "Jobs", group: "", icon: "", description: "" },
		{ name: "nolabel", label: "Lost", group: "", icon: "", description: "" },
	];

	it("folds one group per package and makes a plane from an entry", () => {
		const groups = specGroups(registered);
		expect(groups.map((g) => g.pkg)).toEqual(["nuverse"]);
		const onToggle = vi.fn();
		const notify = vi.mocked(send);
		const at = (expanded: string[]) => {
			const lines = specLines(groups, new Set(expanded));
			draw(
				<SidebarBody keys={lines.map((l) => l.key)}>
					<Specs groups={groups} lines={lines} expanded={new Set(expanded)} onToggle={onToggle} />
				</SidebarBody>,
			);
		};
		at([]);
		act(() => rowOf("ext:nuverse")?.click());
		expect(onToggle).toHaveBeenCalledWith("ext:nuverse");
		at(["ext:nuverse"]);
		act(() => rowOf("ext:nuverse/nuverse.jobs")?.click());
		expect(notify).toHaveBeenCalledWith(
			"create",
			expect.objectContaining({ spec: "nuverse.jobs", kind: "plane", parent: ROOT_ID }),
		);
	});
});

describe("the sidebar", () => {
	it("stacks header, nav, desk folders, Planes, Specs, footer", () => {
		const path = ["sidebar"];
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, {
				loaded: true,
				registered: [
					{ name: "nuverse.notes", label: "Notes", group: "", icon: "", description: "" },
				],
				tree: coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["x"] },
					{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: [] },
				]),
			});
		});
		const item = (id: string, plane: string) => ({
			id,
			kind: "plane",
			original: { plane, params: {} },
		});
		act(() =>
			shipDesks(null, {
				desk0001: { name: "Work", items: [item("item01", "x"), item("item02", "y")] },
			}),
		);
		draw(<Sidebar path={path} />);
		const sections = [...host.querySelectorAll("section")].map((s) => s.getAttribute("aria-label"));
		expect(sections).toEqual(["Navigation", "Work", "Planes", "Specs"]);
		expect(host.querySelector('[data-key="new-desk"]')).toBeNull();
		expect(host.querySelector('[role="separator"]')).toBeNull();
		const nav = host.querySelector('section[aria-label="Navigation"]');
		expect(nav?.querySelector('[data-key="new-plane"]')?.textContent).toContain("New plane");
		const planes = host.querySelector('section[aria-label="Planes"]');
		expect(planes?.querySelector('[data-key="new-plane"]')).toBeNull();
		expect(planes?.querySelector('[aria-label="New plane"]')).not.toBeNull();
		expect(planes?.querySelector('[data-key="x"]')).not.toBeNull();
		expect(host.textContent).not.toMatch(/rail/i);
	});

	it("shows an Add a plane row in Planes while there are none, a click opening Add plane", () => {
		const path = ["sidebar"];
		const load = (children: string[]) =>
			act(() => {
				store.write(path.map((seg) => [seg, null]));
				seed(path, {
					loaded: true,
					registered: [],
					tree: coerceTree([
						{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children },
						...children.map((id) => ({
							id,
							kind: "plane",
							title: id,
							parent: ROOT_ID,
							children: [],
						})),
					]),
				});
			});
		load([]);
		draw(<Sidebar path={path} />);
		const planes = () => host.querySelector('section[aria-label="Planes"]');
		const slot = planes()?.querySelector<HTMLElement>('[data-key="planes:add"]');
		expect(slot?.textContent).toContain("Add a plane");
		expect(slot?.querySelector("svg")).not.toBeNull();
		act(() => slot?.click());
		expect(document.querySelector('[role="dialog"]')).not.toBeNull();
		act(() => closeAddPlane());
		load(["x"]);
		expect(planes()?.querySelector('[data-key="planes:add"]')).toBeNull();
	});

	it("focuses its body on a click in the empty room under the sections", () => {
		const path = ["sidebar"];
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, {
				loaded: true,
				registered: [],
				tree: coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: [] },
				]),
			});
		});
		draw(<Sidebar path={path} />);
		const body = host.querySelector<HTMLElement>('nav[aria-label="Planes"]');
		const scroller = host.querySelector<HTMLElement>('[data-slot="scroll-area"]');
		act(() => scroller?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
		expect(document.activeElement).toBe(body);
	});

	it("collapses every open plane from the Planes title, and has no expand all", () => {
		const path = ["sidebar"];
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, {
				loaded: true,
				registered: [],
				tree: coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["x"] },
					{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: ["x1"] },
					{ id: "x1", kind: "plane", title: "X1", parent: "x", children: [] },
				]),
			});
		});
		act(() => patchSidebar(path, { expanded: ["x"] }));
		draw(<Sidebar path={path} />);
		expect(rowOf("x1")).not.toBeNull();
		const planes = host.querySelector('section[aria-label="Planes"]');
		expect(planes?.querySelector('[aria-label^="Expand all"]')).toBeNull();
		expect(planes?.querySelector('[aria-label="New desk"]')).toBeNull();
		act(() =>
			planes?.querySelector<HTMLButtonElement>('[aria-label="Collapse all planes"]')?.click(),
		);
		expect(rowOf("x1")).toBeNull();
		expect(rowOf("x")).not.toBeNull();
	});
});

describe("folds across a reconnect", () => {
	it("asks every open fold again with its pages, once the new session listens", () => {
		const path = ["sidebar"];
		const sent: TreeFrame[] = [];
		store.setSender((f) => sent.push(f));
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, {
				loaded: true,
				registered: [],
				tree: coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["x"] },
					{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: [] },
				]),
			});
		});
		// The tab's folds before the reconnect: x open, root and x a page further each.
		act(() => patchSidebar(path, { expanded: ["x"], pages: { [ROOT_ID]: 1, x: 1 } }));
		draw(<Sidebar path={path} />);
		const pages = () =>
			sent
				.filter((f) => f.ref.at(-1) === "plane.page")
				.map((f) => (f.payload as { plane_id: string }).plane_id);
		// Not listened to yet: nothing sent into a session that would drop it.
		expect(pages()).toEqual([]);
		act(() => {
			store.dispatch({
				op: OPS.watch,
				ref: [...path, "ops", "plane.page"],
				payload: { event: "*" },
			});
			heardWatches();
		});
		expect(pages()).toEqual([ROOT_ID, "x", "x"]);
		// Once a mount: a second watch asks nothing again.
		act(() => heardWatches());
		expect(pages()).toEqual([ROOT_ID, "x", "x"]);
		store.unwatchAll();
		store.setSender(null);
	});

	it("keeps a page asked, and forgets a fold's pages when it closes", () => {
		const path = ["folds"];
		notePage(path, "x");
		foldBranch(path, "x", true);
		expect(foldsNow(path)).toEqual({ expanded: ["x"], pages: { x: 1 } });
		foldBranch(path, "x", false);
		expect(foldsNow(path)).toEqual({ expanded: [], pages: {} });
	});
});

describe("a plane three levels down under closed folders", () => {
	const path = ["sidebar"];
	const row = (id: string, parent: string, children: string[] = []) => ({
		id,
		kind: "plane",
		title: id.toUpperCase(),
		parent,
		children,
	});
	// Before: root and the top folder, closed. After: the server opened every
	// branch above `d` for this tab and reshipped the tree with them.
	const folded = [
		{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["a", "z"] },
		row("a", ROOT_ID),
		row("z", ROOT_ID),
	];
	const opened = [
		{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["a", "z"] },
		row("a", ROOT_ID, ["b"]),
		row("b", "a", ["c"]),
		row("c", "b", ["d"]),
		row("d", "c"),
		row("z", ROOT_ID),
	];
	const land = (rows: unknown[]) =>
		act(() => {
			seed(path, { loaded: true, registered: [], tree: coerceTree(rows) });
		});

	beforeEach(() => {
		act(() => store.write(path.map((seg) => [seg, null])));
		window.history.replaceState(null, "", "/c/@d");
		resetRouter();
	});

	it("reveals and selects it once the server ships its path open", () => {
		land(folded);
		draw(<Sidebar path={path} />);
		expect(rowOf("b")).toBeNull();
		land(opened);
		for (const id of ["a", "b", "c", "d"]) expect(rowOf(id)).not.toBeNull();
		expect(rowOf("d")?.getAttribute("aria-selected")).toBe("true");
	});

	it("reveals once: a later reship leaves a branch you folded folded", () => {
		land(folded);
		draw(<Sidebar path={path} />);
		land(opened);
		act(() => patchSidebar(path, (s) => ({ expanded: s.expanded.filter((id) => id !== "a") })));
		expect(rowOf("b")).toBeNull();
		land(opened.map((r) => (r.id === "z" ? { ...r, title: "Zed" } : r)));
		expect(rowOf("b")).toBeNull();
	});

	it("lights its top-level folder on the rail", () => {
		land(opened);
		draw(<SidebarRail />);
		const lit = host.querySelectorAll('a[aria-current="page"]');
		expect([...lit].map((a) => a.getAttribute("href"))).toEqual(["/c/@a"]);
	});

	it("lights nothing on the rail while its path is not shipped", () => {
		land(folded);
		draw(<SidebarRail />);
		expect(host.querySelector('a[aria-current="page"]')).toBeNull();
	});
});

describe("dot-named planes", () => {
	const path = ["sidebar-dotted"];
	const rows = [
		{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: ["x", "init"] },
		{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: [] },
		{ id: "init", kind: "plane", title: ".init", parent: ROOT_ID, children: [] },
	];

	beforeEach(() => {
		setShowDotted(false);
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, { loaded: true, registered: [], tree: coerceTree(rows) });
		});
	});

	it("hides them and everything under them, keeping the rows for lookups", () => {
		const tree = coerceTree([
			...rows.slice(0, 2),
			{ id: "init", kind: "plane", title: "Boot", name: ".init", parent: ROOT_ID, children: ["k"] },
			{ id: "k", kind: "plane", title: "K", parent: "init", children: [] },
		]);
		const shown = withoutDotted(tree);
		expect(childrenOf(shown, ROOT_ID).map((r) => r.id)).toEqual(["x"]);
		expect(shown.init.title).toBe("Boot");
		expect(withoutDotted(shown)).toBe(shown);
	});

	it("takes the feed's hidden flag over the name", () => {
		const tree = coerceTree([
			rows[0],
			{ id: "x", kind: "plane", title: "X", parent: ROOT_ID, children: [], hidden: true },
			{ id: "init", kind: "plane", title: ".init", parent: ROOT_ID, children: [], hidden: false },
		]);
		expect(childrenOf(withoutDotted(tree), ROOT_ID).map((r) => r.id)).toEqual(["init"]);
	});

	it("shows them once the footer's switch is on, and hides them again", () => {
		draw(<Sidebar path={path} />);
		expect(rowOf("x")).not.toBeNull();
		expect(rowOf("init")).toBeNull();
		const button = host.querySelector<HTMLButtonElement>("[data-dotted-switch]");
		expect(button?.getAttribute("aria-pressed")).toBe("false");
		act(() => button?.click());
		expect(rowOf("init")).not.toBeNull();
		expect(window.localStorage.getItem("nuspace.dotted")).toBe("shown");
		act(() => button?.click());
		expect(rowOf("init")).toBeNull();
	});

	it("leaves them off the rail too", () => {
		draw(<SidebarRail />);
		const hrefs = [...host.querySelectorAll("a[href]")].map((a) => a.getAttribute("href"));
		expect(hrefs).toContain("/c/@x");
		expect(hrefs).not.toContain("/c/@init");
	});
});

describe("the registered planes", () => {
	it("are replaced whole by a set_registered", () => {
		const props: Record<string, unknown> = { registered: [{ name: "a.one", label: "One" }] };
		applySidebarWrite(props, {
			op: "set_registered",
			registered: [{ name: "b.two", label: "Two", group: "", icon: "", description: "" }],
		});
		expect(props.registered).toEqual([
			{ name: "b.two", label: "Two", group: "", icon: "", description: "" },
		]);
	});

	it("leave dot-named specs out of what the sidebar offers", () => {
		const entry = (name: string) => ({ name, label: name, group: "", icon: "", description: "" });
		const names = coerceRegistered([
			entry("nuverse.empty"),
			entry("nuverse..supervisor"),
			entry("nudemos.memes"),
			entry(".bare"),
			entry("pkg.a.b"),
		]).map((r) => r.name);
		expect(names).toEqual(["nuverse.empty", "nudemos.memes", "pkg.a.b"]);
	});

	it("reload on the Specs chip: one specs.reload, the chip turning until the list lands", () => {
		const path = ["sidebar"];
		const sent: unknown[] = [];
		store.setSender((m: unknown) => {
			sent.push(m);
		});
		act(() => {
			store.write(path.map((seg) => [seg, null]));
			seed(path, {
				loaded: true,
				registered: [
					{ name: "nuverse.notes", label: "Notes", group: "", icon: "", description: "" },
				],
				tree: coerceTree([
					{ id: ROOT_ID, kind: "space", title: "", parent: ROOT_ID, children: [] },
				]),
			});
		});
		draw(<Sidebar path={path} />);
		const chip = () =>
			host.querySelector<HTMLButtonElement>(
				'section[aria-label="Specs"] button[aria-label="Reload specs"]',
			);
		expect(chip()).not.toBeNull();
		act(() => chip()?.click());
		expect(sent).toEqual([
			expect.objectContaining({ ref: ["sidebar", "ops", "specs.reload"], payload: {} }),
		]);
		expect(chip()?.querySelector("[data-busy]")).not.toBeNull();
		act(() => {
			const props = { ...getNode(store.root, path)?.props } as Record<string, unknown>;
			applySidebarWrite(props, {
				op: "set_registered",
				registered: [
					{ name: "nuverse.notes", label: "Notes", group: "", icon: "", description: "" },
					{ name: "nudemos.memes", label: "Memes", group: "", icon: "", description: "" },
				],
			});
			store.setProps(path, props);
		});
		expect(chip()?.querySelector("[data-busy]")).toBeNull();
		expect(host.querySelector('[data-key="ext:nudemos"]')).not.toBeNull();
		store.setSender(null);
	});
});
