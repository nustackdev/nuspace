// The right side of a menu: what the lit Recipe is, its docs, its arguments, its
// group.

import { Badge, ScrollArea } from "@softstone/ui";
import { useLayoutEffect } from "react";
import type { Recipe } from "../core/wire";
import {
	menuArgDefault,
	menuArgName,
	menuArgs,
	menuArgType,
	menuDetailsAbout,
	menuDetailsBody,
	menuDetailsCode,
	menuDetailsDocs,
	menuDetailsGroup,
	menuDetailsHead,
	menuDetailsId,
	menuDetailsLabel,
	menuDetailsSide,
	menuDetailsTile,
	menuDetailsTitle,
	menuNone,
} from "../design";
import { RecipeIcon } from "../icon/RecipeIcon";
import type { MenuModel } from "./useMenu";

export function MenuDetails({
	recipe: { id, icon, title, about, docs, args, group },
	model,
	onCut,
}: {
	recipe: Recipe;
	model: MenuModel;
	/** Whether there is more of it than shows. */
	onCut: (cut: boolean) => void;
}) {
	const { details } = model;
	useLayoutEffect(() => {
		const el = details.current;
		if (!el) return;
		const measure = () => onCut(el.scrollHeight > el.clientHeight);
		const watch = new ResizeObserver(measure);
		watch.observe(el);
		measure();
		return () => watch.disconnect();
	}, [details, onCut]);

	return (
		<ScrollArea
			className={menuDetailsSide}
			viewportRef={details}
			viewportClassName="overflow-y-auto!"
		>
			<div className={menuDetailsBody}>
				<div className={menuDetailsHead}>
					<span className={menuDetailsTile}>
						<RecipeIcon icon={icon} recipe={id} />
					</span>
					<div className="min-w-0">
						<div className={menuDetailsTitle}>{title}</div>
						<div className={menuDetailsId}>{id}</div>
					</div>
				</div>
				<p id={`${model.id}-about`} className={menuDetailsAbout}>
					{about}
				</p>
				{docs ? <Docs text={docs} /> : null}
				<div>
					<div className={menuDetailsLabel}>Arguments</div>
					{args.length ? <Args args={args} /> : <p className={menuNone}>None</p>}
				</div>
				{group ? (
					<div>
						<div className={menuDetailsLabel}>Group</div>
						<Badge variant="outline" size="sm" className={menuDetailsGroup}>
							<span className="truncate">{group}</span>
						</Badge>
					</div>
				) : null}
			</div>
		</ScrollArea>
	);
}

/** Each with its type and its default, as python writes them. */
function Args({ args }: { args: Recipe["args"] }) {
	return (
		<dl className={menuArgs}>
			{args.map(({ name, type, default: value, required }) => (
				<div key={name} className="contents">
					<dt className={menuArgName}>{name}</dt>
					<dd className={menuArgType}>
						{type}
						{required ? (
							<span className={menuArgDefault}>{type ? ", required" : "required"}</span>
						) : null}
						{value === null ? null : (
							<>
								{type ? " = " : "= "}
								<span className={menuArgDefault}>{value}</span>
							</>
						)}
					</dd>
				</div>
			))}
		</dl>
	);
}

/** A docstring: its paragraphs, their line breaks as spaces, and its ``code`` as code. */
function Docs({ text }: { text: string }) {
	return (
		<div className={menuDetailsDocs}>
			{text.split(/\n\s*\n/).map((paragraph, nr) => (
				// biome-ignore lint/suspicious/noArrayIndexKey: a docstring never changes
				<p key={nr}>
					{paragraph.split(/``(.+?)``/s).map((part, i) =>
						i % 2 ? (
							// biome-ignore lint/suspicious/noArrayIndexKey: a docstring never changes
							<code key={i} className={menuDetailsCode}>
								{part}
							</code>
						) : (
							part
						),
					)}
				</p>
			))}
		</div>
	);
}
