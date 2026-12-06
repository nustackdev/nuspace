// A plane's rename, as a sheet step: one input, Save. The sidebar row's sheet
// (./sidebar/PlaneSheet.tsx) and the plane's own ⋯ sheet
// (./plane/PlaneInfoSheet.tsx) both show it; what a save sends is theirs.
//
// The title as it is now, selected, so typing replaces it: the kit's lg
// Input, the touch size. Saved as a slug (../core/names.ts): "" when nothing
// usable was typed, which the callers take as no rename.

import { BottomSheetFooter, Button, Input } from "@nustackdev/ui-kit";
import { useState } from "react";
import { slugName } from "../core/names";
import { mobileSheetForm } from "../design";

export function RenameForm({ title, onSave }: { title: string; onSave: (title: string) => void }) {
	const [draft, setDraft] = useState(title);
	return (
		<form
			className={mobileSheetForm}
			data-rename-form=""
			onSubmit={(e) => {
				e.preventDefault();
				onSave(slugName(draft));
			}}
		>
			<Input
				aria-label="Plane title"
				placeholder="Untitled"
				value={draft}
				onChange={(e) => setDraft(e.target.value)}
				autoFocus
				onFocus={(e) => e.currentTarget.select()}
				enterKeyHint="done"
				size="lg"
			/>
			<BottomSheetFooter>
				<Button type="submit" size="lg">
					Save
				</Button>
			</BottomSheetFooter>
		</form>
	);
}
