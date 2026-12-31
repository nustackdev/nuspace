# Changelog

## Packages shipped from this repo

- **nuspace** (the runtime, the `nuspace` command) — 0.9.2
- **nuspace-ui** (the compiled web bundle) — 0.9.2

Below is the changelog for **nuspace** - the full commit stream. Newest first.
The `nuspace-ui` wheel is the same source tree's vite output and is not tracked
separately here.

## Unreleased

- Tags of recipes say which menu offers them, and which run in another process
- Recipes for pages have a section in the sidebar, a click adds one
- The interface is built on softstone, our design system, and looks the same
- Drag blocks from page to page, on a desk and out of the tray
- Pick the page a block moves to from the block's menu
- A board is a page kind; a page's blocks can follow its width
- Very long pages load as you scroll, and only what is loaded runs
- A list is a page whose blocks have the order of the sidebar
- Pages say what people may do with blocks, and change it while open
- Addresses are simpler: a cell by path or id, and home the first page
- A quick drop lands, also on a page that has only just loaded
- A Block stays where it is when what it is dropped into is gone
- Any cell can be moved into any other, and a page added inside it
- A page added from a pane or tray window opens there, not in full
- Dragging over the text in a tray window says that it replaces it
- Desks with many cells no longer slow the opening of a window as much
- After a move, an open page follows renames of what it is in now
- Dragging between the sidebar, desks, panes and the tray is tested in a browser
- A drop that can't be says why, and one that changes nothing isn't offered
- Drag a pane, header or tray window into the tree to move its cell
- Drag cells into the tray, onto its windows, and along its bar
- Keep up to five cells open in small windows over the stage
- Open a cell to the side or in a new desk from its menu
- Make, rename and order desks in the sidebar, and drag cells between them
- Drop any cell on the stage: beside, above, below, or in full
- Pages show side by side and stacked on a desk, each item with an address
- Add desks to a space, with one called Favorites, the same in all windows
- Every cell has a menu, in the sidebar and in its header
- Pages and drags use the same names and links as the rest of a window
- A cell or Block that moves gets its name the same way as a new one
- Drag a Block onto a Page in the sidebar to move it there
- Blocks sit side by side in columns: drag them by their grip, resize, move with keys
- Drag cells in the sidebar to reorder, nest or bring them to the top
- Add moving a cell anywhere in the space, with a free name there
- A click opens a page at once, and Back returns to where you were
- Call what shows a cell a viewer, apart from where it sits
- Add what all drags share: the chip under the pointer, and scrolling near an edge
- Adding to a cell with thousands inside, and restarting blocks, stays fast in big spaces
- The sidebar shows all of a space, any cell opens, and dots say what runs
- Blocks have labels with spaces, and media Blocks a Config like the inputs
- Kinds of pages say how they look and scroll, and offer only what works
- Images, videos, sounds and files on pages, dropped or taken in place
- More blocks: a table, seven inputs, a ticker, passwords and a unit converter
- Packages can make kinds of pages of their own, from the same parts
- A script works in a space that is stopped too
- A space says what made it, and a script gets in with its path
- Set drawing from another process apart from pages, so other programs can use it
- Hold nuspace and its bundle to matching versions again
- Say in the help what nuspace is now, and drop unused styles
- A window copied over plain http gets a tab of its own
- Closing a window while its page opens is no failure any more
- Say that nothing is there when a page has nothing to run
- The page stays still as a new block takes over from the input line
- Keep what is typed into a page the moment it opens
- The README says what nuspace is now, and how to write a block
- An example of a space with a block of its own, a counter
- Test the sidebar in a real browser, by mouse and by keys
- Escape closes the sidebar of a narrow window however it was opened
- Test in a real browser what fails, and windows side by side
- Say for as long as nuspace is away that nothing typed is kept
- The address follows a page that is renamed or moved, old ones still work
- Blocks don't fail on the params of their page as it closes
- Test in a real browser that blocks can be written, split, joined and removed
- Undo a delete of blocks, which come back where they were
- Keep what was typed last on back, forward, reload and close
- Keep the text of a block that is split off, as it opens
- Test in a real browser that a space keeps what is written in it
- A window says it is connected only once it takes what you type
- Write pages again: blocks, the input line, the insert menu and selection
- Show the pages in the sidebar and open one on the stage
- Rebuild the browser side on pages and blocks, with a tab for each window
- Tell the editor when a text is stored, so blocks can be split and joined
- Keep a text the same in all windows, also when one is just opening
- Open a space from the command line, with its own specs beside it
- Windows with a sidebar and pages, that come back with what was open
- Write prose in markdown blocks, on pages that start empty
- Pages run in processes of their own, and give each block its place to draw
- Clear out the old runtime, kernel and web, to build anew on nucell
- Take nucell in, the reflective system the next nuspace is built on

## 0.9.2 - 2026-12-27

- Release nuspace 0.9.2, nuspace-ui 0.9.2
- A plane opened empty in the sidebar shows planes added to it later

## 0.9.1 - 2026-12-27

- Release nuspace 0.9.1
- Work with nu 0.10.1, and require it
- Dev runs take invisibles from its sibling checkout, as virtuals already was

## 0.9.0 - 2026-12-20

- Web tests keep one dialog context when run against the released kit
- The web bundle builds on the released kit 0.6.0 and core 0.3.0
- Require the nuverse release whose planes follow runs restarted in place
- Release nuspace 0.9.0, nuspace-ui 0.9.0
- The scopes bench passes the lint naming rules again
- The kernel's docs name no store backend, so the driver border check passes
- Cells draw on first sight; menus, sidebar and status read rows the tab watches
- An empty plane's input hint waits a moment, so loading planes never flash it
- Opening the plane already shown by its link keeps its name in the address
- Opening or reloading a plane by its name url loads it instead of spinning
- A slow plane restart keeps its drawing instead of saying the plane draws nothing
- Cell, plane and sidebar skeletons wait the same short moment, so fast loads never blink
- The sidebar's plane branch filter joins its checks logically, so tab programs validate again
- List tests run over the real kit; windowed cells scroll into view on focus or add
- Test that a plane paints lazy lists and virtualized views onto the wire
- The phone and desktop import guard checks real paths and fails on stale ones
- Plane lists window, hold their place and load more at either edge through the kit
- Adding and removing cells get their own plane category, apart from other writes
- Cell frames that have drawn nothing hold a placeholder height until they draw
- The space store can keep a hidden cell's last row while something still needs it
- The web end to end test follows the plane's new category layout
- Plane UI code sits by category, mirroring the plane abilities, with no behaviour change
- The plane wire carries lazy lists, near edge requests and virtualized views
- Tab cells get web's address from their run, with no redis lookup per cell
- Tab cells reuse their plane's web address, not one redis connection each
- Specs group folds stay in the browser, so the sidebar stops opening phantom plane branches
- Adding or removing a cell repaints only that cell; cells drop their status dots
- Plane cells prepare their programs in turns, so ready cells draw before slower siblings
- The browser hears list changes per id and repaints only what actually changed
- The kernel follows planes and runs per row, so cost stays flat at scale
- Follow nu renaming its context brackets to bind and unbind, no behaviour change
- Planes draw themselves through their own programs; the web device keeps no plane logic
- Web code splits into protocol refs, device drivers, shared ops and the device
- Phone menus and dialogs use the kit's touch forms; trays stay off the phone
- Plane links in content drag like sidebar rows; the tray holds five planes
- Drop a node's version slot; old spaces keep a stray key nothing reads
- Stamp only what an op writes, so no write travels to a parent
- Remove plane.on_change; watch a node's own slot or its plane's Children.modified_at
- Count supervise's per-child wakes in the scopes bench, and run it over redis
- Read a plane's cells off its child planes index instead of each child's kind
- Follow a run's chain with one watch for both its moves and removals
- Stop a removed run from its own chain, not on every removal in the space
- Wake exec bodies and run waits only on the slots that can end them
- Wait for a new cell's contents in the live tab test, shipped apart from order
- Add tests that each web write ships only what it changed; bench pane opens
- Ship the sidebar per open branch as a diff, never the whole tree
- Follow each desk plane's chain for titles, never a write elsewhere in the space
- Feed a pane per cell and along its chain, so an edit reships one cell
- Narrow nav to a pane's open and its run's end, never its output
- Pick a plane's viewer by its web class, never by its cells
- Add follow_chain, a pass whenever a node's chain to root changes
- Backfill an older space's plane stamps and index at kernel start
- Index each plane's child planes in sibling order
- Stamp a plane's children on every write to its entries
- Add a scopes bench for op costs and wakes per action
- Dropping a plane on a tray window replaces it; tray drops no longer shift layout
- Drag planes into the tray or the stage center; menus share one order
- Opening a plane focuses it if already shown; menus offer the same open spots
- Tray panes resize from more edges, float over the sidebar, and keep planes readable
- Plane dialog is a small form with icon and name fields; name errors show inline
- Every place a plane shows opens one menu; rename and icon share a dialog
- The tray holds each plane once; opening it again brings that tray forward
- Planes are renamed and given icons in the pane header, not a title block
- Slimmer cell gutters, a grip on the left and a + on the right to add below
- Say in one line when a space's files or port cannot be used
- Tests pass run's restart waits as arguments instead of patching them
- A notification server alive but slow to answer no longer stops the space
- The notification server log is named with the space's other files
- A kernel that fails, its worker fine, stops run at once again
- A terminal already gone when the hangup arrives no longer fails the close
- Three Ctrl+C always leave, even while a run holds the loop busy
- A web run whose pane is gone is stopped, even when its own stop was cut
- Keep web running when a browser tab leaves before its session starts
- Two web tests wait for the state they check and leave no temp dirs
- Closing a tab after restarting its plane no longer leaves the run live
- Failure reports reach a redirected log when they happen, not when the worker ends
- A tab closed as its pane opens no longer prints viewer feed errors
- nav says a pane's failed start once, and stays quiet for a pane just closed
- A pane opened while the notification server restarts draws instead of failing
- A second `nuspace run` on a running space says it is already running
- A notification server gone for good stops the space with an error, not deaf
- A tab's feeds come back after a failed watch, no reload needed
- Test kernels remove the data dirs they make, so tests leave nothing in /tmp
- Tests cover cells that do not build or quit while they run
- Reap names the first few runs a crashed kernel left and counts the rest
- `nuspace run` restarts a lost kernel; a driver stops run only when crash looping
- Web sets its session address again when a restarted notification server lost it
- Closing the terminal stops cleanly; a second Ctrl+C no longer cuts the close
- Commands exit right after telemetry sends, not after its half second batching window
- `nuspace run` readies web beside the kernel, not after it, so it serves sooner
- Specs without an icon show a document; the empty plane's icon shuffles gricons
- `nuspace run` closes cleanly on SIGTERM, the same as Ctrl+C
- Desk and layout ops live under web ops, strips under web utils, not ui
- Web modules regroup by role into server, tab, ui and ops; import paths change
- Web session pipe splits in two: worker client in session, host router in sessions
- Web keeps its session address in the space's redis while it runs, not a file
- A space records at create whether it is throwaway, so readers stop guessing from paths
- Spaces start faster: their trees drop forms before compiling, a fifth fewer nodes
- The notification server is named redis throughout, its dir now infra/redis
- Name and desk id checks use nu's regex terms; local regex atoms dropped
- Web opens on home when no plane is given; None no longer stands for home
- Checks and tree walks use nu's own check and walk primitives, local copies dropped
- Drop a plane lookup step that became a no-op once names resolve at run
- Web session and feed options left out are absent, not None; values take terms
- Web builds once at start; reload refreshes every tab's menus, labels and icons
- Blob tests read the mount url as the term it now is
- Init finds and installs autoseed specs when it runs, by name
- Left out options cut their step; a plane name is looked up when it runs
- Space checks, waits and names are nu values, read when the space opens
- The store format check refuses through the shared check like every other refusal
- Node ops take origin and child filters as terms; telemetry names its event when run
- Reap picks the pool that kills a leftover carrier in one step by its kind
- System plane installs take their cells, names and boot flags as data or terms
- Checks and error reports take every message part as a term, literal or computed
- Checks raise through nu's shared RaiseIf; the local refusal helper is gone
- Specs install only when created, so web starts in seconds instead of minutes
- Entities gain a text line for display; repr becomes plain data for agents and programs
- An Entity's repr is now plain text, readable alike by agents, programs and people
- Docs and comments now name Entity as a primitive, alongside Cell and Plane
- Kinds can draw their own search filters, so search planes stop reading signatures
- Example and dev notes call extension kinds entity kinds, matching the model
- Entity tests pass with nuverse installed beside the test kinds again
- Cells keep their own State and collections of entities that search can find
- The plane listing example runs again against the current plane and space API
- Content kinds name themselves in full, so naming one loads no installed packages
- Progs are validated once when written, not on every run, so planes open faster
- Children reads can leave out child planes, or list only child planes
- Cells become a Form over path segments; web URLs resolve through the same grammar
- Cells are addressed only by path refs; entry ops take refs, node ops take ids
- Ops treat every argument as a term; checks raise when they run
- Cells are addressed by a path ref, resolved strictly when it runs
- Cell fabrics come from the built term; source that fails to build uses none
- Cell output is caught by nustd capture; tracebacks print to stderr like Python
- Selectors replace rules: classes pick nu transforms applied as each prog loads
- Narrow-window sidebar rail keeps its edge line; read-only planes drop the text caret
- Pane runs now live until the pane closes, so cells added by anyone run
- Copying ids, links and cells now works when nuspace is opened over plain http
- Node ids are minted slugs, names are slug-safe, and the browser never mints ids
- Node icons draw through the kit icon, generated gricon included, wherever they appear
- Nodes and specs without an icon show a generated gricon instead of a page
- Generated names read adjective-noun plus a four-character tail that doubles as color
- Specs become named entry points to one install; classes ship from each cell's node
- Fold system planes into the kernel, beside the code that seeds and boots them
- Plane composition moves to nuverse; nuspace keeps only the kernel contract progs need
- Cells added from a tab get the web class, so they draw there
- The inspector shows a plane's facts in a plain table from the kit
- Watch tests wait for a pane to settle before counting what it resends
- Tab feeds watch the entries they show, so edits elsewhere stop resending them
- Run, places and export modules pass the linter and formatter again
- Needs the nu release with pools and live entry points; tests get httpx
- Web notes say stage and place, and undo restores cells where they were
- Kernel tests name the core prog a plane runs, not a backend
- Changelog entries trimmed to the fourteen word limit
- Open and close tests allow booted planes that run once and end each open
- Home, search, settings, indexer, pruner and reactions leave nuspace for nuverse's system planes
- A shown plane can open again in the tray, with a run of its own
- The inspector spaces its sections so info, prog and cells read apart
- Stage drop tests expect the place labels the desk drops now show
- Planes without UI open in a read-only inspector showing their info, prog and cells
- A reload chip on Specs rescans installed packages without restarting the web
- Add plane makes the empty plane from nuverse and hides dot-named service specs
- Desk drop labels say place and add to column instead of stack
- The pane rerun test allows more time for its commits on a loaded machine
- Home, scroll, layout and desk tests follow pane ids, runs, execs and live listing
- Home history tiles and desk titles redraw again when a plane is renamed
- Web device tests cover pane ids, the inspector, exec statuses and URL resolving
- Cells made in a pane work again; sidebar, heads and trails follow entry changes
- Sidebar hides flagged planes, lets the server name new ones, refreshes the add list
- Plane and cell keys leave the web UI; panes say which viewer draws them
- Assembly tests cover runs, reap as lost, rules and the live specs listing
- The address bar shows each plane's path; links copy as paths or permalinks
- Shape and packaging tests follow plane views, pane rows and the live listing
- Pane and nav tests cover two panes on one plane and inspector panes
- The web UI opens panes by their own ids, drawing each pane's cells apart
- Restarting a cell from a pane refuses a cell that pane does not show
- Pane heads and the inspector follow every change to their plane, new cells included
- The browser can ask which cell a path URL names, so path links load
- The registry read at open is gone; the live listing still refuses unknown packages
- Home's Now and Recent read runs and execs; the backend column is gone
- Panes get their own ids, so one plane runs in two panes of a tab
- The supervisor leaves for nuverse; init leaves planes another system plane holds
- Web tests cover views, recents, every-plane sidebar, installs and the services' new homes
- A run whose plane moves restarts there, so its paths follow the plane
- Rules by class wrap a cell's prog at load; runs carry an env children inherit
- Links drawn by cells use permalinks; cell URLs resolve from paths or ids
- The web lists installed specs live and rescans them from the sidebar's reload chip
- Hand-made planes and cells record their spec; the web's + runs the spec's install
- Every plane shows on the web; views replace web rows; recents keep cell chains
- Web UI code speaks of the stage instead of the canvas and main area
- The sidebar hides dot-named planes, with a footer switch to show them per device
- The web UI drops page from its copy: the reading width is now doc
- Home, search, settings and web's service planes come from install trees at space init
- The web UI splits into shell, stage, solo, desk, tray and per-pane viewers
- Floating windows become the tray, shared live across the browser tabs of a device
- Shape tests check the run and exec sheets and their indexes
- System plane tests run on paths and runs; reload tests become prog reconcile tests
- Local spaces still get the supervisor and reactions at init until nuverse ships them
- Kernel tests cover nested planes, cell reloads, restarts and crash sweeps on runs
- Panes start runs with their tab in the env, restarting one cell in place
- A new space holds only root and .init; supervisor and reactions install themselves
- A plane's prog places and supervises its cells itself, with nuspace's composition blocks
- The kernel hosts each run on a pool carrier; backends are gone
- Runs record kernel-dispatched work; execs record each cell running inside a run
- State and content merge into one scope per cell, reached through its path
- CLI tests make their plane specs with a prog instead of a backend
- Planes and cells become nodes in planes: names, paths, links, a removal log
- Run kernel, web and cell workers on nustd's pool protocol, same behavior
- Planes open in floating windows at the bottom, as a side overlay or anywhere

## 0.8.4 - 2026-12-02

- Release nuspace 0.8.4, nuspace-ui 0.8.4
- Phone sidebar and planes line up with the header on one 16px keyline
- Phone sheets lean on the kit: held content, group separators, a large rename field
- Phone desk pages swipe on the kit pager, drawn lazily, counter still live
- Phone sidebar is the kit's screen sheet; its chevrons and + are proper buttons
- Phone frame and bottom bar come from the kit, current place drawn in heavier ink
- Phone screens wear the kit's app bar: 16px title, 44px actions, plain Done
- Phone long-press and swipe to close use the kit's gestures
- Phone back, sidebar and edit mode ride on the kit's history, same behavior
- Skeleton and loading waits come from the kit, the same timing as before
- Phone header cleanup after the new navigation, nothing changes on screen
- Phone editing cells shows Done in the header, the bottom bar steps aside
- Phone gets a bottom bar for the sidebar, home, search and settings
- Phone screens get an in-app back, with add and plane actions in the header

## 0.8.3 - 2026-11-28

- Release nuspace 0.8.3, nuspace-ui 0.8.3
- Move to nu 0.9.2 and ui-kit 0.5.0

- Phone sidebar's + moves to the dock: one + everywhere, Add plane over the sidebar
- Narrow desktop windows show the sidebar as a rail that opens over the content
- Phone plane sheet can rename, change icon and add a plane inside; + adds inside too
- Plane icon picker now comes from the shared Nu kit, recent picks kept
- Phone cells being edited show a distinct wash under the finger
- Phone + opens one sheet to add cells, add planes or edit cells
- Phone cells keep native long-press, and the plane sheet can restart the plane
- iOS no longer zooms in when tapping into an input
- Flat nu favicons and app icons, no glow or shadow
- Phone plane and cell sheets show their facts and last run, read only
- Phone screens share one fixed header, desks page with arrow buttons instead of dots
- Phone planes and desk pages scroll their last cell clear of the floating buttons
- Phone sidebar groups desks into titled sections, each strip one line with composite icons
- Phone desk folders show one row per item, strips as stacked icons and titles
- Phone shell can no longer pull in desktop only code, checked by a test
- Phone desk folders show strips, columns and panes like desktop, each opening its page
- Phone sidebar lines every row on one grid: one icon size, one chevron column
- Phone desks page through their panes with a swipe, with dots and a counter
- Phone planes read as one stacked column, with long-press cell actions and adding cells
- Phone sidebar slides in full screen, with floating buttons and long-press plane actions
- Touch devices load a separate mobile shell, with a banner while the connection drops
- Pane menu shows the plane's facts and run, and edits its key; title @ toggle removed
- Cell menu shows the cell's facts and last run, and edits its key
- Code cells run only on shift+enter, never on blur or escape

## 0.8.2 - 2026-11-27

- Release nuspace 0.8.2, nuspace-ui 0.8.2
- Imports Provide from nu's flattened context package
- Runs on nu's context frames; throwaway roots reach workers as values shipped with them
- Fabric brackets follow nu's keyword-only Provide signature
- A cell that clears its drawn view shows No view instead of a skeleton
- Deleting cells or a plane toasts an Undo; plane delete no longer asks first
- Worker apps pass field reads and watched events through to the browser
- Space meta follows nu's form rework, so refs and values can share its methods
- README gallery drops the agents demo, matching the website
- README demo videos show the nuspace 0.8 reshoot
- README names the logic primitives instead of example scenarios
- README says what the space composes into, with uniform badges and links
- nuspace-ui releases only at a nuspace version, checked before publishing

## 0.8.1 - 2026-11-23

- Release nuspace 0.8.1
- Dragging a cell near the edge of a pane or the sidebar scrolls it
- Web planes arrange cells in rows and strips, rearranged by drag and drop
- Moving within a plane is split from transferring cells and planes elsewhere
- A cell can move to another plane from its menu
- Picking from the slash menu on an empty text cell no longer fails
- New plane sits under New desk, and empty planes and desks offer an add row

## 0.8.0 - 2026-11-20

- Release nuspace 0.8.0
- An example script reads and changes a space with no kernel or web running
- Run supervises kernel and web as one tree, restarting web with backoff
- Nuspace runs on the current nu core, every node and bracket in its style
- Entry points take a root term, so a throwaway space is a temp mount
- Checks before a space opens look through a read only mount of its root
- A space's metadata is read, checked and written as nu ops over one form
- Entry points run their checks as plain sequences, since none of them yields a value
- Open browser tabs through the shared nustd fabric instead of a copy of our own
- Run keeps the kernel and web in pooled workers, each built where it runs
- Opening a browser tab is its own fabric, apart from the space's building blocks
- A space's files, locks and metadata go through one mounted data directory
- Open yields nothing; a body keeps results in a ref, like everything else
- The command line runs init and throwaway spaces inside one held term
- Run records the kernel's exit status in a ref the caller reads after
- Waiting for infra, kernel or web and opening a tab are plain nu flow
- Entry point checks and disk writes run as nu steps, not fake resources
- Web serves blobs from the same store spec the assembly binds around it
- Kernel and web always take a space's path; the example initializes its space first
- Run initializes a new space first; infra, kernel and web each run alone too
- Kernel requires infra, web requires a kernel; run holds infra through kernel crashes
- Infra runs as its own entry point, owning the notification server while it lives
- Entry points check what they need running through one requirement block, refusing otherwise
- Init flags a space once set up; kernel, web and open refuse one without
- Core, kernel and web each set up a space through their own init
- The space runtime's modules and helpers drop leading underscores, named for what they hold
- The kernel owns the notifier; web needs a running kernel, open works without one
- The space example runs kernel and web as two processes, web restarted on exit
- The command line runs whichever assembly made a space, and runs web alone too
- Kernel and web run as separate supervised processes; open gives ops without drivers
- Registry warnings name the assembly as the source of a space's own envs
- Each driver gets its own lock and log; processes share one notifier safely
- Kernel and web code now name no file, store backend, port or process
- Web runs as one driver handed its addresses; a session cell without web fails plainly
- A pane whose run a kernel ended on stop or crash asks for it again
- Tabs of an earlier open are cleared by a commit, never by deleting files
- A space records which assembly made it; local alone decides where stores live
- The kernel owns its whole life in one driver, from reap to close
- Reap and close end only started runs; asked runs stay pending for the next kernel
- The kernel makes its own live run indexes; the space store init no longer does
- Running a space splits into reusable blocks and one local assembly, behaviour unchanged
- Code cells save on shift+Enter, matching the kit; cmd+Enter still adds a cell
- Enter in a plane title opens an input line instead of a text cell
- Window chrome bars share one height, button size and edge lines
- Sidebar controls share one glyph size, icons keep theirs
- Run finds a free port when none is given, and says so when one is taken
- Search hits draw through a switch built at load, like any cell ui

## 0.7.5 - 2026-11-17

- Release nuspace 0.7.5
- Planes and cells note how they were made: by hand, from a spec or by the system

## 0.7.4 - 2026-11-16

- Release nuspace and nuspace-ui 0.7.4
- New empty pages start untitled with the caret in the title
- Blobs are kept as plain files by default, so uploads of any size are kept
- Pane header drops the plane icon, the breadcrumb starts with the trail
- Add a space blob store and file uploads for cells, served over http

## 0.7.3 - 2026-11-16

- Release nuspace and nuspace-ui 0.7.3
- Home's Recent timeline shows the last hour, so long runs never hide short ones
- System planes get minted ids, reserved keys and readable titles, found by key
- Home execution rows and timeline lanes name their plane without linking to it
- Sidebar hover buttons shrink to the fold chevron's size, rows and titles alike
- Boot skeleton gets its top gap back above the title

- Drop unused cell and status wire fields; ref classes cover every feed op
- Cells can make their pane follow the bottom or scroll, for chat style output
- Opening a deep plane opens its sidebar folders, and only the sidebar reads its tree
- Each open pane is its own node, so a rename no longer resends its cells
- Pane menu Width choice now reaches the server and sticks
- Urls are /p/<plane> and /d/<desk>; old plane links now read page not found
- Plane and cell ids given from outside must be slugs, so they read cleanly in urls
- Add plane and / menus fold packages by focus, with flat rows that wrap
- Pane breadcrumbs come from the server, so they show under collapsed sidebar branches
- Desk header shows only the desk name and close; items stay in the sidebar
- Search runs on Enter in any filter, on the new nu input contract
- Option Cmd click opens a plane to the side; panes get a close button again
- Desks get a header to switch items and leave; panes close from their menu
- Sidebar drops say what they do, refuse with a reason, and never shift rows
- Flat desk shell, one plane frame, and a page, board or full width setting
- Plane width replaces the compact and full width flags; update specs that set them

## 0.7.2 - 2026-11-13

- Release nuspace and nuspace-ui 0.7.2
- Home, settings and search follow the new layout model; plane links share one helper
- New planes get a default icon when created without one
- Home, settings and search planes get clean sectioned layouts with real tables
- Drops show the region they make, and single planes stack anywhere
- Sidebar states use the kit hover, press and selected washes in both themes
- Desks keep each item on its own, programs get item ops, cross-desk drags commit once
- The web device moves to nuspace.web, the devices package is gone
- Group the web device by area: desk ops under desks, shipped planes together

## 0.7.1 - 2026-11-12

- Release nuspace and nuspace-ui 0.7.1
- Dragging the sidebar folds it straight to its rail and back, no gaps or doubles
- The sidebar folds to an icon rail, its bars line up with pane headers
- Desk folders list items and strips, save, reset, rename, close and reorder
- The sidebar is built from uniform sections and rows, nav follows the roles
- Panes drag by their header and show one not found pane for anything missing
- The canvas shows one plane or strip, with px column widths and drops
- Every desk item has its own url, links inside it remember where you went
- Desks hold plane items and strips that remember their saved and last plane
- Pins are gone, a Favorites desk takes their place
- Removing a plane takes it off every desk, even with no browser open
- Desks live in the web store and reach every tab live, with a seeded Favorites
- System planes home, search and settings are found by role, not fixed ids
- Opening a plane with no view or no plane says so instead of hanging
- A pane's bar shows the plane's breadcrumbs, with parents one click away
- Plane spacing reduced to one top pad, title gap and end run-off
- Search and spec setup no longer carry state over between runs
- Home shows space stats, a yearly heatmap, history, live runs and recent runs
- A background indexer counts planes and cells added per day so Home opens fast
- The sidebar lists installed specs under Specs instead of Extensions
- See, copy and edit a plane's ID and key, with its key shown under the title
- The cell menu always offers copying the key, with clearer ID and key icons
- See, copy, set and remove a cell's id and key from its controls
- An empty plane list shows just New plane, its shortcut always visible
- The boot screen says Booting your space instead of waking up
- Jump to Home from anywhere with Cmd+Shift+H, shown in the sidebar
- Reopened planes no longer flash their old cell output before rendering fresh
- New and empty planes put the cursor in the cell input right away

## 0.7.0 - 2026-11-10

- Release nuspace and nuspace-ui 0.7.0 on nu 0.7.2, virtuals 0.2.2 and ui-kit 0.4.1
- Web device type hints import cleanly, and the reload test waits for state
- Minting an id refuses a NULL prefix instead of passing NULL along
- A place reached by a key that finds nothing now raises on reads too
- Empty indexes read explicit defaults, so worker picks, home links and cell statuses work
- The web lint config matches the installed linter, so checks run clean again
- Simpler worker and search reads, and docs that name the right brackets
- Remove dead helpers, share common reads, and name browser fields after the data model
- Reaction and stop tests wait for what they check, so loaded runs stay green
- Closing a space ends live runs as interrupted; headless opens still write device rows
- Open a space behind a host lock and format check, with fresh tabs each open
- Restart one cell in place, and rerun finished panes when a cell is added or edited
- Rebuild the web device on its own stores: lazy sidebar, panes, nav, failure toasts
- Reactions skip changes landing while their last run is live, never waiting it out
- Rebuild init, supervisor, reload and reactions as system planes on the new stores
- Rebuild the kernel on the run records, with worker placement and reaping at open
- Keys take uppercase letters, and spec planes build cell programs before any commit opens
- Rewrite core ops on the new stores: strict raises, state places, planes from specs
- Rebuild the store layout: space, state and web stores, plus the op errors
- Move nuspace onto the new source tree: shapes, ops, kernel, system planes, devices

## 0.6.5 - 2026-11-07

- Release nuspace 0.6.5 requiring nuverse 0.3.7, so installs get working planes and cells

## 0.6.4 - 2026-11-07

- Release nuspace and nuspace-ui 0.6.4 on nu 0.7.1, virtuals 0.2.1 and ui-kit 0.4.0
- Telemetry sends only known nuspace events and stays off in every major CI
- Cmd+Enter at the end of text leaves no empty line behind
- Writing keeps to prose islands: arrows stop at other cells, input lines join in
- Plane menus share one layout; sidebar menu gains copy id and close items
- Text cells read as one document: arrows cross seams, Backspace merges, Cmd+Enter splits
- Writing in a plane: honest hints, slash in empty text, arrows across text cells
- Move onto the new reactive flows; failing arms now restart, isolate or fail their run
- Workers come from the hardened pool: one stop grace, no orphans, clean exit causes

## 0.6.3 - 2026-11-05

- Release nuspace and nuspace-ui 0.6.3 on nu 0.7.0 and virtuals 0.2.0
- Reads of containers that may never exist give empty instead of failing
- A space creates every fixed store container at open, so reads find them
- Kernel, supervisor and boot list create their containers up front at open
- Move onto nu's NULL model: absent reads checked by existence, safe defaults

## 0.6.2 — 2026-10-30

- Release nuspace 0.6.2 on nu 0.6.8 and nuverse 0.3.5
- Trim the README description to what nuspace is, dropping the example list
- Keep space data in .nuspace and find spaces like git, with a home default
- Export usage tracking from ops so planes can count first-run steps
- Package planes get their own id and reopen the same plane across runs
- Bare plane names default to nuverse, so first runs need no package name
- Restructure telemetry tracking
- Edit README and summary to match the new identity lines

## 0.6.1 — 2026-10-27

- Release nuspace 0.6.1, built on nuspace-ui 0.5.8 and ui-kit 0.3.6
- Update sidebar and seed tests for the new rail layout
- Restructure the sidebar into nav rows, pinned, planes and extensions, one keyboard stop
- Pick plane icons from the whole lucide set, loaded on demand

## 0.6.0 — 2026-10-26

- Release nuspace 0.6.0, built on nuspace-ui 0.5.7 and nu 0.6.7
- Every plane keeps its own icon from creation, shown as stored everywhere
- Cells add no spacing of their own, so each program lays out its view
- Keep the whole desk in browser history; links open here, Option opens beside
- Group the seeded ui planes apart from services, and split content into kind and search

## 0.5.7 — 2026-10-25

- Release nuspace 0.5.7, built on nuspace-ui 0.5.6 and nuverse 0.3.4
- Register planes, cells and content only through installed packages, named by package and name
- Rename snippets to cells, so planes, cells and content are the three extension points
- Add Content items, new and find, and drop snippet ops
- Add Content: typed items any cell writes, searched by kind in the Search plane

## 0.5.6 — 2026-10-22

- Release nuspace 0.5.6, built on nu 0.6.6 and nuspace-ui 0.5.5
- Polish CLI wording
- Polish the README wording to match the site
- Track opens and planes or cells added and removed, never blocking, explained in telemetry status
- Rework the README with demo videos and install paths
- Give connection tests room to boot on a busy machine

## 0.5.5 — 2026-10-20

- Release nuspace 0.5.5, built on nu 0.6.5, UI kit 0.3.4 and nuverse 0.3.3
- Keep cell menus in charge of the keyboard, wrap arrow travel, new favicons
- Restart a plane or a single cell from their menus
- Add an empty plane built into every space, pinned atop Add plane
- Polish palette rows: whole text floats over the list, arrows wrap around
- Show a friendly waking up note when the first boot runs long
- Open any installed plane straight from the command line, replacing the demo command
- Name installed planes and snippets after their package, so two packages never clash
- List installed packages and the planes each adds, replacing the install doctor
- Print a compact nuspace header on open instead of the big Nu logo
- Ship nuverse's everyday planes with every install, demos install on their own
- Show nucore and nustd versions alongside nuspace's own in the version line

## 0.5.4 — 2026-10-17

- Point the demos extra at nudemos, the renamed home of the demo spaces
- Add light and dark hero demo GIFs to the README
- Trim the README header spacing above the navbar
- Add the square logo to the README header

## 0.5.3 — 2026-10-14

- Release nuspace 0.5.3, built on nu 0.6.3 and UI kit 0.3.3
- Search popup folds snippets into groups, ticks a group or everything at once
- One run command opens a space in a browser, or headless with nothing drawn
- Try a Nu demo in a throwaway space with one command
- Make a directory a space without opening it to run
- Doctor reports versions, missing pieces, extras and installed extensions
- Empty cell pinned atop the / menu, starting from a program that runs
- A dismissed cell menu leaves its cell selected, controls shown while open
- Extensions get their own home; commands map one to one onto host presets
- nuspace stands alone: no nuverse dependency, extensions come only from install
- Park the agent and its Claude Code chats in the archive for now
- Sidebar and panes resize and fold on the kit's split panels
- nuverse Config sections open again, paired with their body by id

## 0.5.2 — 2026-10-12

- Release nuspace 0.5.2, built on nu 0.6.2 and UI kit 0.3.2
- Plane order tests follow the picker: plain, then chat, then jobs
- Web device comments and tests name Starlette, no longer FastAPI
- Install pulls only the fabrics a space runs on; nuspace[all] brings the rest
- A space starts seconds faster, skipping a full check of its own system program
- Chat's other box keeps its body under the section id the accordion now pairs by
- Sidebar fills follow one ladder, and clicking a row lights the whole row
- The shell moves to calmer Dusk and Paper grounds with neutral hover and selection
- Unsupervising a plane forgets its last run in the same step it stops

## 0.5.1 — 2026-10-08

- Release nuspace 0.5.1, built on nu 0.6.1 and UI kit 0.3.1
- Background loops and open pages react to changes instead of checking every second
- The sidebar shows the arrow cursor on its rows, like a native app
- nuverse snippets and planes load only when used, so cells loading together cannot deadlock
- Cells drawing at once on one worker take turns sending their frames
- Cells reach browser tabs over a frame pipe, so fast edits no longer hang the server

## 0.5.0 — 2026-10-06

- Release nuspace 0.5.0, built on nu 0.6.0 and UI kit 0.3.0
- Snippet and plane cells hold their program as a term, with no wrapping function
- Search finds input cells whose value equals the query
- Gray dark theme for the window frame, with sidebar fills you can actually see
- New password generator and unit converter example snippets
- New input snippets: text, number, slider, switch, select and date, configurable and live
- Search matches whole words only, so a query no longer hits inside longer words
- New Table snippet: an editable data table kept in the cell, live across tabs
- Dock chips highlight on hover, and their menu only closes panes
- Open planes sit side by side on a scrolling desk, navigated by a minimap dock
- New plane is the tree's first row, pinned while the tree scrolls
- New plane moves from the top bar to a heading over the tree
- The Add plane popup is grouped and searchable, like the / menu
- Cell controls sit in thin gutters either side, showing per row
- Tab from a selected cell moves on to what comes after it
- New cells hand the keyboard to what they draw, like a text editor or a lens
- Plane listings, run lookups and plane moves stay fast as a space grows
- The / menu is a command box: grouped, searchable, icons and descriptions
- Cell code and text use the kit's unified code and markdown editors
- Cells live apart from planes, addressed by their own id everywhere
- Editing a drawn cell's code redraws it on the open page
- Snippets ship as packages with ops, and chats write content into them
- Chats keep one Claude Code conversation across turns and restarts
- Programs commit their own changes, so chat turns no longer stall on locks
- Claude Code chat returns as a plane, its agent part of nuspace
- Sidebar tooltips keep their delay, and plane titles show no tooltip
- The sidebar opens a little narrower and resizes within saner bounds
- Sidebar titles use the full row until their controls appear
- Even cell spacing, one gutter at a time, status on the code toggle
- Read-only planes can copy cell ids and view each cell's source
- A rebuilt web bundle shows on restart in a checkout, no reinstall
- Program code reads plainly: forms, lambdas and fallbacks replace hand-rolled helpers
- The split button's tooltip shows its shortcut
- The search shortcut sits in its own chip
- The web UI can build against a local ui-kit checkout, never for a wheel
- Keyboard shortcuts sheet, new plane keys, split on Option, one plane menu everywhere
- Plane ids sort in one plain call
- Follows the core's single rule for missing values
- Shortcut hints read right on every platform and share one look
- Operations write what they make to the record or a given ref, never returning it
- Pins move into the sidebar header, aligned with search; divider shows on scroll
- The web UI needs ui-kit 0.2.4 for the soft pinned tiles
- Runs on the new core: program locals live in memory frames, context is read-only
- Pinned planes sit on filled tiles without borders, matching the sidebar rows
- Interrupted cell runs are recorded as interrupted again, read from the run record
- Moves to Nu's per-task context; interrupted runs record as ok until fixed
- Context names each module uses are declared in one place, with no behaviour change
- Moves to Nu's pure context refs, with no change in behaviour
- Moves to Nu's typed collection refs, with no change in behaviour
- New planes appear whole in one step, with live status from the first frame
- Every plane now says what it runs on, sync work in processes, drawing async
- Planes can wake on any state change, so idle chats cost nothing
- Search plane titles and text cells from the sidebar, results landing live
- Plane and cell state live in their own store, apart from the kernel's
- Planes run whole on pluggable backends, and the kernel never slows with use

## 0.4.1 — 2026-09-27

- Pages and apps start faster, since every worker reads the store directly

## 0.4.0 — 2026-09-25

- Cells and planes still loading show skeletons, not blank space or No view
- Browser tabs show the open plane's title and emoji, or the nu logo
- Menus, dialogs, empty states and chips now come from the shared kit
- Opening a missing or headless plane says so instead of showing an empty page
- Cells that draw nothing show a quiet No view chip on every plane
- Drag planes into a split, drag tabs to reorder, cmd-click opens a browser tab
- Pin planes to a row at the top of the sidebar, reorder them by dragging
- Home and settings start with their own icons, a house and a gear
- A settings plane with a telemetry switch, and home lives at its own address
- Planes write like a document: Enter, Cmd+Enter, Backspace across text cells, and box selection
- A wider sidebar by default, and clicking a resize handle resets its width
- The plane icon sits in the gutter beside the title, and the emoji tab opens first
- Planes lay out on one grid, so gutters never hang past a narrow pane
- Empty planes show how to start, and the cell menu says when nothing matches
- Start typing on an empty line and a text cell opens with your words
- Planes take an icon or emoji, picked from the title or the sidebar menu
- New cells from a snippet open showing what they draw, not their code
- Rename a plane by editing its title in place, on any plane
- New lens snippets browse the current plane, or a cell picked from a dropdown
- A Lens snippet browses any shape in the store as cascading columns
- A Jobs plane makes headless planes and sets their code, boot and restart
- Supervised cells can restart after a fixed delay, so a job can run periodically
- Plane rows open in split from a hover button, and cut-off names show in tooltips
- The sidebar shows the nuspace wordmark, and planes no longer jump when scrolling starts
- A calmer, collapsible sidebar with hover chevrons and GitHub and docs links
- Tooltips wait a moment before showing, the same everywhere
- Apps become Planes: registered data seeded with cells, created from one add plane popup
- The sidebar is one tree of planes, reordered and nested by dragging rows
- Everything is called a plane or a cell, across the interface, wire and code
- Interface text, labels and messages now use normal sentence case
- A home page shows recent pages, a live overview and how to get started
- Split panes get a tab bar to switch, rename and close them
- A compact page setting tightens the header and drops the space below
- Panes get a settings menu, resize handles and side scrolling when crowded
- Pages keep their own settings, like editable and full width, apart from system ones
- Open several pages side by side in one tab, each running on its own
- Watch live runs, workers and planes from their own sidebar pages
- Tests split per package, with shared helpers in one place
- One example opens a space with the bundled extensions and nothing else
- A page opened before it finishes being created still comes up
- Resize the sidebar, and cell controls show on hover and stay in view
- A cell finishing no longer breaks drawing for the other cells on its page
- Every cell renders the same way, and / inserts any registered snippet
- Publish nuverse on its own tag so the extensions ship separately
- Pick any registered snippet from the / menu
- An open page runs every cell as soon as you land on it, even after a restart
- Ship apps and snippets as nuverse, a separate package found on install
- Run a cell the moment it is added to an open page, and stop it when removed
- Forget old browser tabs on open, and give the web example prose and program cells
- Open a space from one call or the command line, with extensions found on install
- Serve the browser from a device that tracks tabs and never runs planes
- Start, restart, reload and route planes through ordinary services on workers
- Run cells on workers through one kernel that records, stops and reaps every run
- Add the operations every part of a space is built from
- Store planes, cells and runs apart, and let a program declare its own typed state
- Clear the v3 source out of the way for the v4 rewrite

## 0.3.1 — 2026-09-23

- Opening a page no longer slows down with each extra cell on it
- Navigating away clears the old page at once instead of blinking through it
- Keep workers ready in advance, so opening a plane no longer waits for one to start
- Draw a page without a web server loaded behind it, so it opens much sooner
- Let a chat work as long as the work takes, and stop it only when it is stuck
- Always get a way to say something else, whatever a turn drew
- Watch a chat work step by step, and never get a broken answer
- Ask a chat for something and it draws the answer and how you reply

## 0.3.0 — 2026-09-21

- Make a chat, ask it for something, and watch it work the space
- See how a job is set to run, and edit what it does in a real editor
- Keep pages and jobs in separate sidebar sections, and make either in one click
- Collapse the whole interface to one sidebar and one viewer over any plane
- A plane now says whether it draws and whether you can edit it
- Open a space in the browser and write prose and programs into a plane's cells
- Boot a browser tab with the chrome it holds before anything is drawn
- Let a cell draw on a browser connection, and let a driver say which planes are up
- Run a space of planes and cells, each cell with its own restart policy
- Clear the v0.2 source out of the way for the v0.3 rewrite

## 0.2.1 — 2026-09-17

- Open a page on quiet air and its own name instead of decoration
- Type where you want a block instead of choosing what to make first
- Adding or deleting a block now leaves every other block on the page running
- Hovering a page block now reveals only that block's controls, and they hide again
- Slow the block controls' tooltips so passing over them says nothing
- Wipe a block's ui before it reruns, so its refs stop duplicating
- Give every block the same hover chrome: insert, drag, copy, code and status
- Follow nu 0.5.0's import split so apps and snippets keep resolving the fabrics

## 0.2.0 — 2026-09-15

- Root a snippet's refs under its own block, so an author never says where
- Hand a snippet the page and section ids in place of a namespace string
- Key a section's scratch kv by id, so one block can name another
- Delete the mount walk and the fields round trip the browser read blocks from
- Declare screens as slots and boot the browser with writes rather than an envelope
- Add the agent sidebar: a nuagent run on Space.agent, a conversation on Space.chat, and a ChatRef pinned on the shell

## 0.1.1 — 2026-09-14

- Depend on nucore and nustd[all]: a space reaches most fabrics, so picking extras only defers the ImportError
- Resolve ui-kit from the registry and drop the sibling-checkout aliases

## 0.1.0 — 2026-09-14

- Add CI/CD: publish-nuspace and publish-nuspace-ui workflows, trusted publishing, tag-driven releases
- Rename the distribution nuspace-py to nuspace, make nuspace-ui a hard dependency
- Keep a hot spare worker so navigation skips the spawn
- Let the page worker follow its own sections instead of respawning
- Give workers the store's change feed and drop the proxy workaround
- Run a whole page in one pool worker
- Run page sections in pool workers with the connection's session proxied in
- Attach the apps and page supervisors and assemble the space in one tree
- Add the lens surface: shape reflection as Miller columns
- Add the apps web surface and compose both drivers into one space
- Add the web layer: pages ref, nav ref and the reactive driver
- Bind the reconcile attrs with Let instead of SetCmd
- Flatten pages onto parent and children relations, drop recursive addressing
- Add the pages submodule and break the shapes import cycle
- Organize apps into shapes, ops and runner
- Replace the runner with a reactive apps driver on nu.mp_pool
- Add the runner: one Nu tree that dispatches apps onto a worker pool
- Add a recursive shape slot and runtime-depth addressing
- Remove the imperative driver layer
- Make every block a Nu program addressed by tpl
- Restore the left inset on flat rail rows
- Extract the shared rail row, header and roving focus into components
- Unify the section status and spec contracts into one home
- Decompose the lens surface into interactions over per-op refs
- Decompose the apps surface into interactions over per-op refs
- Decompose the pages surface into interactions over per-op refs
- Restructure the ui project into app, design, components and refs
- Remove a stray character that broke taste_app import
- Add the taste app: a nuagent run over the movie shelf
- Mount Apps in the demo; flatten apps in the probe scripts
- Build the Apps pillar on a space-lifetime supervisor
- Add the Movies app to the demo
- Fix theme color-scheme, banner noise, and the lens cursor on pop
- Restyle lens on the design system
- Rebuild the pages rail: layout, reveal model, keyboard
- Give pages a real masthead
- Make the demo's port and store env-overridable
- Rebuild the shell chrome on kit components; add theming
- Add a biome config for the nuspace ui bundle
- Replace the prose leaf with a ProseMirror editor
- Resolve the worker's kv scope from config; add the Ticker demo page
- Adopt nu.prog for section construction
- Rebuild pages on an out-of-process section executor
- Add section path tags in both modes and + text / + llm section templates
- Fix section mounting: mount only ui refs under the owning section's path prefix
- Add Pages section: recursive Page shape, PagesRef with nested rail + section canvas, code/display modes
- Add Apps section: nested Group shape, AppsRef with tree+editor, router depth, CRUD flows
- Fix LensRef: strip runtime payload mutation; browser owns cursor, server stateless
- Add nuspace 3-page shell: Apps/Pages/Lens routes, HeaderRef + SidebarRef, LensRef path-as-observable
- Upgrade nuspace to ui-kit 0.1.3 and use kit's registerRefEntry directly
- Add LensRef v1: nuspace server + ui split, refs/lens, examples/lens_demo, App.tsx dupe fix
- Wipe web/ mvp: rm server + block ui; rename ui to shell; scaffold refs/ + nuspace_ui.py entry
- Fix Space ref read-back: proxy body/tag wiring; add read_probe example
- Rewrite nuspace core as Nu-dialect: typed Shape refs (Space/App/Page/Section, AppsRef/SectionsRef with .add/.run), examples/{run,seed_direct,seed_via_proxy}.py; gut CLI, drop old primitives/control/app
- Reorganize src/nuspace/ui/ into src/nuspace/web/{server,ui}; fix tailwind @source path
- Refactor nuspace to kind-blind: block is just a snippet, mount enumerates ui refs from the term; add editable code mode + update_snippet primitive; empty-block creation
- Add stat block kind: reactive display of another text block's value
- Add per-block display/code toggle and + new page / + new block ui actions
- Add nuspace mvp v0: python host, react spa, kv primitives, cli, text-block snippet load
- Add dev scaffolding
- Init nuspace
