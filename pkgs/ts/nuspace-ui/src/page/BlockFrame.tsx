// The frame around every Block of a Page: its gutters, and what its Run draws.
//
//   going, nothing drawn   two skeleton lines, once it is late. No Run on the
//                          screen yet, as while it restarts, is the same
//   ok, nothing drawn      "No view", so it is never an invisible gap
//   failed                 the error, in place of what it drew
//   else                   what it draws
//
// The frame holds 50px while nothing is drawn (`blockFrameUndrawn`).
//
// What the Page leaves out is not there: no `+` and no inserts in the menu
// without `adds`, no Delete and no way to another Page without `removes`,
// nothing to drag it by without `drags`, and with a `bare` frame no gutters at
// all, what it draws taking the whole width.
//
// Memoized on what it shows, and it reads its own Run: a write about a Block
// renders that Block, never the Page. Its callbacks reach the Page through
// `hands` at event time.

import type { Path } from "@nustackdev/ui-core";
import {
	Badge,
	cn,
	NodeChildren,
	pathKey,
	Skeleton,
	shallowEqual,
	Tooltip,
	TooltipContent,
	TooltipTrigger,
	useChildCount,
	useNodeSelect,
	useSkeletonDelay,
} from "@nustackdev/ui-kit";
import { memo, type PointerEvent, type RefObject, useEffect } from "react";
import { RunError } from "../cell/RunError";
import type { Frame, RunProps } from "../core/wire";
import {
	blockFrameBare,
	blockFrameUndrawn,
	docBlock,
	docBlockDragged,
	docBlockRow,
	docProgram,
	docProgramFields,
	docProgramHeadless,
	docProgramHeadlessChip,
	docProgramLoading,
	docProgramLoadingLine,
	docProgramLoadingLineShort,
} from "../design";
import { LeftGutter, RightGutter } from "./Gutter";
import { DropMarks } from "./layout/DropMarks";
import { LAYOUT_ROW, type Mark } from "./layout/drag";

/** What a Block calls back on its Page, by id. */
export type BlockHands = {
	setEl: (id: string, el: HTMLElement | null) => void;
	/** A plain press landed in the row. */
	pressed: () => void;
	/** A press in what the Block draws: a drag out of it selects Blocks. */
	range: (e: PointerEvent, id: string) => void;
	/** A press on its grip. `onClick` for one that never becomes a drag. */
	grip: (e: PointerEvent, id: string, onClick: () => void) => void;
	/** The caret arrived in what it draws, elsewhere in its row, or left (null); `nowhere`: for no other element. */
	caret: (id: string, where: "ui" | "row" | null, nowhere: boolean) => void;
	/** It drew something, and what it drew has mounted. */
	drawn: (id: string) => void;
	/** Its Run ended, well or not. */
	over: (id: string) => void;
	plus: (id: string) => void;
	plusAbove: (id: string) => void;
	restart: (id: string) => void;
	remove: (id: string) => void;
	/** It is to go to another Page. */
	move: (id: string) => void;
	select: (id: string) => void;
};

const UI = "[data-block-ui]";

export const BlockFrame = memo(
	function BlockFrame({
		id,
		path,
		hidden,
		fed,
		selected,
		alone,
		ownRow,
		mark,
		dragged,
		frame,
		drags,
		adds,
		addsAbove,
		removes,
		hands,
	}: {
		id: string;
		/** Where its Run draws. */
		path: Path;
		/** Drawn but not shown: an input line stands in for it, or it is leaving. */
		hidden: boolean;
		/** An input line or another Block feeds it text it has not taken yet: out of sight until it has, unless it failed. */
		fed: boolean;
		selected: boolean;
		/** The one selected Block, which shows its controls. */
		alone: boolean;
		/** It has a row to itself, no strip around it. */
		ownRow: boolean;
		/** Where a drag would drop on it. */
		mark: Mark | null;
		/** It is the one that is dragged. */
		dragged: boolean;
		frame: Frame;
		/** It can be put elsewhere. */
		drags: boolean;
		/** Blocks can be added beside it. */
		adds: boolean;
		/** One has a place right above it. */
		addsAbove: boolean;
		/** It can be removed. */
		removes: boolean;
		hands: RefObject<BlockHands>;
	}) {
		const { state, error } = useNodeSelect(
			path,
			(n) => {
				const { state, error } = (n?.props ?? {}) as Partial<RunProps>;
				return { state: state ?? "going", error: error ?? "" };
			},
			"node",
			shallowEqual,
		);
		const draws = useChildCount(path) > 0;
		const over = state !== "going";
		const bare = frame === "bare";
		const key = pathKey(path);

		// After everything inside has mounted, so an editor in it is known.
		// biome-ignore lint/correctness/useExhaustiveDependencies: again for each Run.
		useEffect(() => {
			if (draws) hands.current.drawn(id);
			if (over) hands.current.over(id);
		}, [draws, over, id, key, hands]);

		return (
			// biome-ignore lint/a11y/noStaticElementInteractions: a press anywhere in a Block ends the selection
			<div
				ref={(el) => hands.current.setEl(id, el)}
				data-block={id}
				{...(ownRow ? { [LAYOUT_ROW]: id } : null)}
				hidden={hidden || (fed && state !== "failed")}
				data-selected={alone ? "" : undefined}
				className={cn(!bare && docBlockRow, dragged && docBlockDragged)}
				onPointerDown={(e) => {
					if ((e.target as Element).closest(UI)) hands.current.range(e, id);
				}}
				onMouseDown={(e) => {
					if (e.button === 0) hands.current.pressed();
				}}
				onFocus={(e) => hands.current.caret(id, e.target.closest(UI) ? "ui" : "row", false)}
				onBlur={(e) => {
					// Within the row, the focus that follows says where it went.
					const to = e.relatedTarget as Node | null;
					if (!e.currentTarget.contains(to)) hands.current.caret(id, null, to === null);
				}}
			>
				{bare ? null : (
					<LeftGutter
						id={id}
						onDrag={drags ? (e, onClick) => hands.current.grip(e, id, onClick) : undefined}
						onPlus={adds ? () => hands.current.plus(id) : undefined}
						onPlusAbove={addsAbove ? () => hands.current.plusAbove(id) : undefined}
						onRestart={() => hands.current.restart(id)}
						onMove={removes ? () => hands.current.move(id) : undefined}
						onDelete={removes ? () => hands.current.remove(id) : undefined}
						onSelect={() => hands.current.select(id)}
					/>
				)}
				<div
					className={cn(bare ? blockFrameBare(selected) : docBlock(selected), blockFrameUndrawn)}
					data-block-body=""
				>
					<DropMarks mark={mark} />
					<div className={docProgram} data-block-program="">
						{state === "failed" ? (
							<RunError title="This block failed" error={error} />
						) : draws ? (
							<div className={docProgramFields} data-block-ui="">
								<NodeChildren path={path} />
							</div>
						) : over ? (
							<NoView />
						) : (
							<Waiting key={key} />
						)}
					</div>
				</div>
				{adds && !bare ? <RightGutter onPlus={() => hands.current.plus(id)} /> : null}
			</div>
		);
	},
	({ path: a, ...x }, { path: b, ...y }) => pathKey(a) === pathKey(b) && shallowEqual(x, y),
);

function NoView() {
	return (
		<div className={docProgramHeadless}>
			<Tooltip>
				<TooltipTrigger asChild>
					<Badge variant="dashed" size="sm" className={docProgramHeadlessChip}>
						No view
					</Badge>
				</TooltipTrigger>
				<TooltipContent side="bottom">This block draws nothing</TooltipContent>
			</Tooltip>
		</div>
	);
}

/** Nothing for the kit's skeleton delay, so a quick Block never flashes. */
function Waiting() {
	if (!useSkeletonDelay()) return null;
	return (
		<div className={docProgramLoading} aria-busy="true" data-view-loading="">
			<Skeleton shape="text" delay={false} className={docProgramLoadingLine} />
			<Skeleton shape="text" delay={false} className={docProgramLoadingLineShort} />
		</div>
	);
}
