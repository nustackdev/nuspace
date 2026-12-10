// The plane dialog: a plane's name and icon, edited in one small kit
// `Dialog`. Who opens it and what a save writes is ./dialog.ts.
//
// One line: the icon's button on the left, which opens the kit's icon picker,
// the name's field on the right. Under it, Cancel and Save. Enter in the
// field saves, Escape (or a click off it) cancels. "Rename..." opens it with
// the name selected, "Change icon..." with the picker open; a pick lands in
// the button and hands the caret back to the name, so Enter saves both.
//
// A save writes only what changed: a name as its slug (`renameTo`), nothing
// when it comes out empty or the same; the icon when it is not the one it
// opened with.
//
// Mounted once, by the desktop root (../App.tsx).

import {
	Button,
	Dialog,
	DialogClose,
	DialogContent,
	DialogFooter,
	DialogTitle,
	IconButton,
	IconPickerContent,
	Input,
	Popover,
	PopoverTrigger,
} from "@nustackdev/ui-kit";
import { useRef, useState } from "react";
import { planeDialogName, planeDialogRow } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { RECENT_ICONS } from "../icon/parse";
import { TITLE_FALLBACK } from "../pane/titles";
import {
	closePlaneDialog,
	type OpenPlaneDialog,
	type PlaneDialogRequest,
	renameTo,
	usePlaneDialog,
} from "./dialog";

/** The dialog's accessible name. */
export const PLANE_DIALOG_TITLE = "Rename plane";

export function PlaneDialog() {
	const open = usePlaneDialog();
	// The last request, so the dialog keeps its look while it fades out.
	const last = useRef<OpenPlaneDialog | null>(null);
	if (open) last.current = open;
	const req = last.current;
	return (
		<Dialog open={open !== null} onOpenChange={(next) => next || closePlaneDialog()}>
			{/* A fresh body per request: a draft never outlives the dialog it was typed in. */}
			{req ? <PlaneDialogBody key={req.seq} req={req} /> : null}
		</Dialog>
	);
}

function PlaneDialogBody({ req }: { req: PlaneDialogRequest }) {
	const [name, setName] = useState(req.name);
	const [icon, setIcon] = useState(req.icon);
	const [picking, setPicking] = useState(false);
	const field = useRef<HTMLInputElement | null>(null);
	const save = () => {
		const next = renameTo(name, req.name);
		if (next) req.rename(next);
		if (icon !== req.icon) req.setIcon(icon);
		closePlaneDialog();
	};
	const pick = (next: string) => {
		setIcon(next);
		setPicking(false);
	};

	return (
		<DialogContent
			width={360}
			showClose={false}
			aria-describedby={undefined}
			data-plane-dialog={req.planeId}
			onOpenAutoFocus={(e) => {
				e.preventDefault();
				// The picker once the dialog holds the focus, so its trap does not take it back.
				if (req.focus === "icon") setPicking(true);
				else {
					field.current?.focus();
					field.current?.select();
				}
			}}
			onCloseAutoFocus={(e) => {
				if (!req.onDone) return;
				e.preventDefault();
				req.onDone();
			}}
		>
			<DialogTitle className="sr-only">{PLANE_DIALOG_TITLE}</DialogTitle>
			<form
				className={planeDialogRow}
				onSubmit={(e) => {
					e.preventDefault();
					save();
				}}
			>
				<Popover open={picking} onOpenChange={setPicking}>
					<PopoverTrigger asChild>
						<IconButton variant="outline" aria-label="Change icon">
							<NodeIcon icon={icon} id={req.planeId} size="md" />
						</IconButton>
					</PopoverTrigger>
					<IconPickerContent
						value={icon}
						onPick={pick}
						onRemove={() => pick("")}
						recentKey={RECENT_ICONS}
						side="bottom"
						align="start"
						// Back to the name, so Enter saves what was picked.
						onCloseAutoFocus={(e) => {
							e.preventDefault();
							field.current?.focus();
						}}
					/>
				</Popover>
				<Input
					ref={field}
					aria-label="Name"
					value={name}
					placeholder={TITLE_FALLBACK}
					spellCheck={false}
					autoComplete="off"
					onChange={(e) => setName(e.target.value)}
					className={planeDialogName}
				/>
			</form>
			<DialogFooter>
				<DialogClose asChild>
					<Button variant="ghost">Cancel</Button>
				</DialogClose>
				<Button onClick={save}>Save</Button>
			</DialogFooter>
		</DialogContent>
	);
}
