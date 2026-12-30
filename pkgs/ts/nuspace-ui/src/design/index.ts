// nuspace design layer. Tokens and class recipes, nothing that renders.
//
// nuspace has no visual identity of its own. It consumes the design system at
// go/projects/nustackdev/design/ exactly the way @nustackdev/ui-kit and nudle
// do: L2/L4 semantic token names, never raw hexes.
//
// What lives here is only the vocabulary the system has not had to describe
// yet, because nudle tools are tool chrome and a Page is a document you
// write in: block gutter, grip, hover and selection affordances, the slash
// menu, and the density rule for a document surface.
//
//   tokens.css         document tokens, both themes
//   shell.ts           the frame: sidebar beside the stage
//   desk.ts            a desk on the stage: its header, columns, panes, and drops there
//   viewer.ts          a Viewer: its frame, its header and its body
//   document.ts        class recipes for the document surface
//   cell.ts            a Cell shown as it is
//   tray.ts            the tray: where it sits, its windows, a drop on it
//   sidebar.ts         the sidebar: header, footer, section, row, action row
//   menu.ts            the menu of a Cell, and the rows of the menus of Recipes: the / menu, Add page
//   drag.ts             what rides under the pointer in a drag
//   blockframe.ts       the BlockFrame around every shown block
//
// Two rules hold this directory together:
//
//   No JSX            A recipe is a string. Anything that renders lives with
//                     the feature that renders it.
//   No wire words     Nothing in here reads a field off the wire. Design only
//                     maps a name to a class string.
//
// This barrel is the import path. Nobody reaches past it into a module.
// Anything in here that turns out to be generic graduates to ui-kit.

export * from "./blockframe";
export * from "./cell";
export * from "./desk";
export * from "./document";
export * from "./drag";
export * from "./menu";
export * from "./shell";
export * from "./sidebar";
export * from "./tray";
export * from "./viewer";
