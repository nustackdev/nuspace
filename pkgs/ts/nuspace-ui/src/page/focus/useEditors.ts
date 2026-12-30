// The markdown editors of the Blocks, as nu-ui hands them over.
//
// A Block that draws a nu-ui markdown editor (a MarkdownRef) has it registered
// at its own tree path while it is mounted. That path is under the address of
// the Block's Run, so the Page asks nu-ui what is there (`markdownAt`), and
// hears it arrive, change or leave by subscribing (`subscribeMarkdown`). No
// DOM query: what drew the editor around it is none of the Page's business.
//
// Two things for each editor that takes commands: its intents are heard (and
// routed, ../intents.ts), and its handle's arrival is told, so a focus request
// parked for the Block is consumed (./useFocusRouting.ts).
//
// An editor is there before it takes commands: a program opens one in steps,
// the text first and editing a frame later, and nu-ui hands out a handle
// only while it is editable. So the Page can tell "an editor is here, not yet
// open for editing" (a parked request keeps waiting) from "nothing here" (it
// is let go).
//
// An editor registers in its own mount, which runs before the Page's effects.
// So the Blocks are also swept for editors already there, whenever they change.
//
// An editor saves on a quiet moment and on blur. Back, forward, a reload and
// closing the window blur nothing, so what was typed last is saved here as the
// Page leaves the screen, before the server hears of it and ends the Page.

import { type Path, pathKey } from "@nustackdev/nu-ui";
import { markdownAt, subscribeMarkdown } from "@nustackdev/nu-ui/nodes";
import type { MarkdownHandle, MarkdownIntent } from "@softstone/ui/markdown";
import { useCallback, useEffect, useLayoutEffect, useRef } from "react";
import type { Block } from "../blocks";

export function useEditors(
	page: Path,
	blocks: Block[],
	on: {
		/** An intent from a Block's editor. True when acted on. */
		intent: (block: string, i: MarkdownIntent) => boolean;
		/** A Block's editor handed its handle: it takes commands now. */
		registered: (block: string) => void;
		/** A Block's editor left, and none is there now. */
		vanished: (block: string) => void;
	},
): void {
	const now = useRef({ page, blocks, on });
	now.current = { page, blocks, on };
	/** The handle each Block's intents are heard on, and how to stop. */
	const heard = useRef(new Map<string, { doc: MarkdownHandle; off: () => void }>());
	const pageKey = pathKey(page);

	/** Hear the handle of Block `id` as nu-ui has it now, or none. */
	const sync = useCallback((id: string) => {
		const block = now.current.blocks.find((b) => b.id === id);
		const doc = block ? (markdownAt(block.path)?.handle ?? null) : null;
		const was = heard.current.get(id);
		if (was?.doc === doc) return;
		was?.off();
		heard.current.delete(id);
		if (!doc) return;
		heard.current.set(id, { doc, off: doc.onIntent((i) => now.current.on.intent(id, i)) });
		now.current.on.registered(id);
	}, []);

	// biome-ignore lint/correctness/useExhaustiveDependencies: the path is compared by value.
	useEffect(() => {
		const { page } = now.current;
		const map = heard.current;
		const off = subscribeMarkdown(page, (path, entry) => {
			const block = now.current.blocks.find((b) => b.path.at(-1) === path[page.length]);
			if (!block) return;
			sync(block.id);
			if (entry === null && !markdownAt(block.path)) now.current.on.vanished(block.id);
		});
		return () => {
			off();
			for (const h of map.values()) h.off();
			map.clear();
		};
	}, [pageKey, sync]);

	// Layout, as those of the editors in it go after this, and what the window
	// shows is told in an effect.
	useLayoutEffect(() => {
		const save = () => {
			for (const { doc } of heard.current.values()) doc.commit();
		};
		window.addEventListener("pagehide", save);
		return () => {
			window.removeEventListener("pagehide", save);
			save();
		};
	}, []);

	useEffect(() => {
		for (const id of new Set([...heard.current.keys(), ...blocks.map((b) => b.id)])) sync(id);
	}, [blocks, sync]);
}
