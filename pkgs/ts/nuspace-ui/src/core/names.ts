// Node names, browser side. Mirrors `nuspace/utils/names.py`.
//
// A name is slug-safe: `[A-Za-z0-9_.-]+`, never `.` or `..`. Every rename
// input commits through `slugName`, so what is typed is what the server takes.

/** `text` as a name: spaces to `-`, anything else not allowed dropped. "" for nothing usable. */
export function slugName(text: string): string {
	const slug = text
		.trim()
		.replace(/\s+/g, "-")
		.replace(/[^A-Za-z0-9_.-]/g, "");
	return slug === "." || slug === ".." ? "" : slug;
}
