// The groups of a menu, to narrow it by one of them, and All. One line, the lit
// one always in view.

import { useLayoutEffect, useRef, useState } from "react";
import { menuGroup, menuGroupsBar, menuGroupsLine } from "../design";
import type { MenuModel } from "./useMenu";

/** Room kept beside the lit one, past the fade, so its neighbor shows too. */
const BESIDE = 48;

export function MenuGroups({ model: { group, groups, narrow } }: { model: MenuModel }) {
	const ref = useRef<HTMLDivElement | null>(null);
	const [more, setMore] = useState({ left: false, right: false });
	const measure = () => {
		const el = ref.current;
		if (!el) return;
		const left = el.scrollLeft > 1;
		const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
		setMore((m) => (m.left === left && m.right === right ? m : { left, right }));
	};

	// biome-ignore lint/correctness/useExhaustiveDependencies: `measure` only reads the element
	useLayoutEffect(() => {
		const el = ref.current;
		if (!el) return;
		const watch = new ResizeObserver(measure);
		watch.observe(el);
		// A plain wheel goes sideways here. React's own listener is passive.
		const wheel = (e: WheelEvent) => {
			if (el.scrollWidth <= el.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
			e.preventDefault();
			el.scrollLeft += e.deltaY;
		};
		el.addEventListener("wheel", wheel, { passive: false });
		return () => {
			watch.disconnect();
			el.removeEventListener("wheel", wheel);
		};
	}, []);

	// biome-ignore lint/correctness/useExhaustiveDependencies: another group is another scroll
	useLayoutEffect(() => {
		const el = ref.current;
		const on = el?.querySelector<HTMLElement>('[data-state="on"]');
		if (!el || !on) return;
		const from = on.offsetLeft - BESIDE;
		const to = on.offsetLeft + on.offsetWidth + BESIDE;
		if (from < el.scrollLeft) el.scrollLeft = from;
		else if (to > el.scrollLeft + el.clientWidth) el.scrollLeft = to - el.clientWidth;
	}, [group]);

	return (
		<div className={menuGroupsBar}>
			{/* biome-ignore lint/a11y/useSemanticElements: a fieldset is of a form */}
			<div
				ref={ref}
				role="group"
				aria-label="Groups"
				onScroll={measure}
				className={menuGroupsLine(more)}
			>
				{[{ group: null, any: true }, ...groups].map(({ group: one, any }) => (
					<button
						key={one ?? ""}
						type="button"
						tabIndex={-1}
						aria-pressed={one === group}
						data-state={one === group ? "on" : "off"}
						onClick={() => narrow(one)}
						className={menuGroup(any || one === group)}
					>
						<span className="truncate">{one ?? "All"}</span>
					</button>
				))}
			</div>
		</div>
	);
}
