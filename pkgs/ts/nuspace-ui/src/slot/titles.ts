// What a slot calls its plane when the plane gives no name, or is not there.
// Shared by every face of a slot (desktop, tray, phone), so none imports another.

import { NOT_FOUND_TEXT } from "./NotFound";

// The Plane the server inits with no name shows this instead. A placeholder,
// muted, so it cannot be mistaken for a title that is really there.
export const TITLE_FALLBACK = "Untitled";

/** What a slot whose plane is absent says. */
export const ABSENT_TEXT = NOT_FOUND_TEXT.plane;
