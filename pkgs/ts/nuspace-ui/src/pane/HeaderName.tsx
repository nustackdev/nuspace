// The plane's name on its own crumb in the pane header, renamed in place.
//
// At rest it is a button showing the name, truncated like any crumb; a click
// (or Enter on it) swaps in the kit's `InlineEdit` on the same spot. Enter
// and a blur commit, Escape puts the name back. Enter then goes on into the
// plane (`onEnter`, the pane's to wire). What is typed commits as a
// name (`renameTo`): a slug, and nothing at all when it comes out empty or
// unchanged, so a stray click and leave is no rename.
//
// Only where the plane takes a rename (the web viewer's planes, editable or
// not: the name is not one of its cells); elsewhere the header draws the
// kit's plain `BreadcrumbPage`. Whether it is editing is the pane's
// (`naming`), so a plane just made with no name can open with the caret in
// it (./Pane.tsx).
//
// The header around it is the pane's drag handle: the field is not
// draggable, so selecting its text never drags the pane.

import { InlineEdit, OverflowTooltip } from "@nustackdev/ui-kit";
import { slugName } from "../core/names";
import { paneHeaderInput, paneHeaderName } from "../design";
import { TITLE_FALLBACK } from "./titles";

/** What a typed name commits as: its slug, or null for no rename (empty, or the name it has). */
export function renameTo(typed: string, current: string): string | null {
	const next = slugName(typed);
	return next && next !== slugName(current) ? next : null;
}

export function HeaderName({
	title,
	name,
	focused,
	naming,
	onNaming,
	onRename,
	onEnter,
}: {
	/** The name shown: the plane's, else the fallback. */
	title: string;
	/** What the field opens with: the plane's own name, "" while it has none. */
	name: string;
	focused: boolean;
	/** Whether the field is open. */
	naming: boolean;
	onNaming: (on: boolean) => void;
	/** A changed, non-empty name. */
	onRename: (title: string) => void;
	/** The edit ended on Enter, renamed or not: on into the plane. */
	onEnter?: () => void;
}) {
	if (naming) {
		return (
			<InlineEdit
				initial={name}
				label={`Rename ${title}`}
				className={paneHeaderInput}
				inputProps={{ placeholder: TITLE_FALLBACK, draggable: false, spellCheck: false }}
				onCommit={(value, how) => {
					onNaming(false);
					const next = renameTo(value, name);
					if (next) onRename(next);
					if (how === "enter") onEnter?.();
				}}
				onCancel={() => onNaming(false)}
			/>
		);
	}
	return (
		<OverflowTooltip label={title} side="right">
			<button
				type="button"
				data-drag-title
				aria-current="page"
				aria-label={`Rename ${title}`}
				className={paneHeaderName(focused)}
				onClick={() => onNaming(true)}
			>
				{title}
			</button>
		</OverflowTooltip>
	);
}
