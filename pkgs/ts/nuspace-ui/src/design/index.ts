// nuspace design layer. Tokens and class recipes, nothing that renders.
//
// nuspace has no visual identity of its own. It consumes the design system at
// go/projects/nustackdev/design/ exactly the way @nustackdev/ui-kit and nudle
// do: L2/L4 semantic token names, never raw hexes.
//
// What lives here is only the vocabulary the system has not had to describe
// yet, because nudle tools are tool chrome and a Page the Viewer draws is a
// document you write in: block gutter, grip, hover and selection
// affordances, the slash menu, and the density rule for a document surface.
//
//   tokens.css         document tokens, both themes
//   shell.ts           the frame: sidebar beside the stage, and the pane on it
//   pane.ts            one pane: its header, body and settings menu
//   document.ts        class recipes for the document surface
//   sidebar.ts         the sidebar: header, footer, section, row, action row
//   menu.ts            a page's menu, and the registry menus' rows: the / menu, Add page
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
export * from "./document";
export * from "./menu";
export * from "./pane";
export * from "./shell";
export * from "./sidebar";
