// The plane dialog: a plane's name and icon, edited in one small kit
// `Dialog`. Who opens it and what a save writes is ./dialog.ts.
//
// A plain kit form: a title with the dialog's close, two kit `Field`s, and
// the footer. "Icon" is the plane's icon, big, on a soft tile that opens the
// kit's icon picker (a pen shows on its corner on hover and keyboard focus;
// the picker has Remove while an icon is set). "Name" is a kit `Input`,
// "Untitled" while empty, its trouble as the field's error under it
// (`nameError`). Save only once something changed and nothing is wrong;
// Cancel. Enter in the name saves, Escape (or a click off it) cancels;
// Escape in the open picker only closes the picker.
//
// "Rename..." opens it with the name selected, "Change icon..." with the
// picker open and the caret in its search. A pick lands on the tile, and
// closing the picker hands focus back to the tile.
//
// The picker's popover is modal: it traps focus. It has to, opened from a
// menu: the menu closes under it a beat later and hands focus to its own
// trigger, outside the dialog. A popover that let focus go would take that
// for a click away and close; the trap brings focus back to the search.
//
// A save writes only what changed: a name as its slug (`renameTo`), nothing
// when it comes out the same; the icon when it is not the one it opened with.
//
// Mounted once, by the desktop root (../App.tsx).

import {
	Button,
	Dialog,
	DialogClose,
	DialogContent,
	DialogFooter,
	DialogHeader,
	DialogTitle,
	Field,
	IconButton,
	IconPickerContent,
	Input,
	Popover,
	PopoverTrigger,
	useFieldControl,
} from "@nustackdev/ui-kit";
import { Pen } from "lucide-react";
import type * as React from "react";
import { useId, useRef, useState } from "react";
import { planeDialogHint, planeDialogHintGlyph, planeDialogTile } from "../design";
import { NodeIcon } from "../icon/NodeIcon";
import { RECENT_ICONS } from "../icon/parse";
import { TITLE_FALLBACK } from "../pane/titles";
import {
	closePlaneDialog,
	nameError,
	type OpenPlaneDialog,
	type PlaneDialogRequest,
	renameTo,
	usePlaneDialog,
} from "./dialog";

/** The dialog's title. */
export const PLANE_DIALOG_TITLE = "Edit plane";

/** The dialog's width, px: the kit's small dialog, as the confirm dialog's. */
const WIDTH = 384;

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

/** The kit Input, wired to the Field it sits in: its id, its error, invalid. */
function FieldInput(props: React.ComponentProps<typeof Input>) {
	const f = useFieldControl();
	return <Input id={f?.id} aria-describedby={f?.describedBy} invalid={f?.invalid} {...props} />;
}

function PlaneDialogBody({ req }: { req: PlaneDialogRequest }) {
	const [name, setName] = useState(req.name);
	const [icon, setIcon] = useState(req.icon);
	const [picking, setPicking] = useState(false);
	const field = useRef<HTMLInputElement | null>(null);
	const tile = useRef<HTMLButtonElement | null>(null);
	const iconId = useId();
	const error = nameError(name, req.name, req.taken);
	const renamed = error ? null : renameTo(name, req.name);
	const changed = renamed !== null || icon !== req.icon;
	const save = () => {
		if (error) return;
		if (renamed) req.rename(renamed);
		if (icon !== req.icon) req.setIcon(icon);
		closePlaneDialog();
	};
	const pick = (next: string) => {
		setIcon(next);
		setPicking(false);
	};

	return (
		<DialogContent
			width={WIDTH}
			aria-describedby={undefined}
			data-plane-dialog={req.planeId}
			onOpenAutoFocus={(e) => {
				e.preventDefault();
				if (req.focus === "icon") {
					// The tile first, so the dialog holds the focus and the picker
					// hands it back there; then the picker, which takes it.
					tile.current?.focus();
					setPicking(true);
				} else {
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
			<DialogHeader>
				<DialogTitle>{PLANE_DIALOG_TITLE}</DialogTitle>
			</DialogHeader>
			<form
				className="grid gap-4"
				noValidate
				onSubmit={(e) => {
					e.preventDefault();
					save();
				}}
			>
				<Field id={iconId} label="Icon">
					<Popover modal open={picking} onOpenChange={setPicking}>
						<PopoverTrigger asChild>
							<IconButton
								ref={tile}
								id={iconId}
								variant="soft"
								aria-label="Change icon"
								className={planeDialogTile}
							>
								<NodeIcon icon={icon} id={req.planeId} size="3xl" />
								<span aria-hidden="true" className={planeDialogHint}>
									<Pen className={planeDialogHintGlyph} />
								</span>
							</IconButton>
						</PopoverTrigger>
						<IconPickerContent
							value={icon}
							onPick={pick}
							onRemove={() => pick("")}
							recentKey={RECENT_ICONS}
							side="bottom"
							align="start"
						/>
					</Popover>
				</Field>
				<Field label="Name" error={error}>
					<FieldInput
						ref={field}
						value={name}
						placeholder={TITLE_FALLBACK}
						spellCheck={false}
						autoComplete="off"
						onChange={(e) => setName(e.target.value)}
					/>
				</Field>
			</form>
			<DialogFooter>
				<DialogClose asChild>
					<Button variant="ghost">Cancel</Button>
				</DialogClose>
				<Button disabled={!changed} onClick={save}>
					Save
				</Button>
			</DialogFooter>
		</DialogContent>
	);
}
