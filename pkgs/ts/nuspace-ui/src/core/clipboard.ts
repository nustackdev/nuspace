// Copying an id, with the menu row it came from saying so, and copying a
// link, with a toast saying so.
//
// A menu row that copies stays open on its press and reads "Copied" for a
// moment: the menu is where the eye is, so the answer goes there too. A
// clipboard the browser refuses is quiet, as the row would be with no
// clipboard at all. A row that closes its menu (a link) says it in a toast
// instead, a refusal too.
//
// The write itself is the kit's `copyText`, which falls back to the old copy
// command where the async clipboard is missing (plain http off localhost).

import { copyText, toast } from "@nustackdev/ui-kit";
import { useCallback, useEffect, useState } from "react";

/** How long a row reads "Copied". */
const COPIED_MS = 1200;

/** Copy `text` and say so in a toast. */
export async function copyWithToast(text: string): Promise<void> {
	if (await copyText(text)) toast({ title: "Copied", description: text });
	else toast({ tone: "danger", title: "Could not copy", description: text });
}

/** Copy `text` on a menu row's select, keeping the menu open, and whether it just did. */
export function useCopyRow(text: string) {
	const [copied, setCopied] = useState(false);

	useEffect(() => {
		if (!copied) return;
		const t = window.setTimeout(() => setCopied(false), COPIED_MS);
		return () => window.clearTimeout(t);
	}, [copied]);

	const onSelect = useCallback(
		(e: Event) => {
			e.preventDefault();
			void copyText(text).then((ok) => {
				if (ok) setCopied(true);
			});
		},
		[text],
	);

	return { copied, onSelect };
}
