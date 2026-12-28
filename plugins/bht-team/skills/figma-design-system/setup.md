# Seeding a design file

Read this when you run the ux agent's setup mode, create a design file, or seed a file's variables, styles and base kit, and when a Figma limit, a plan or a seat stops a step.

## New file and setup

The ux agent's setup mode (ux, "Setup mode") builds a repo's design file once, in this order. Each step finds by name what is there before it creates anything, so a run that stopped carries on where it stopped.

1. **The file.** The file the base-branch profile names. When it names none, create one with `create_new_file`, do nothing else, and return its link: steps 2 to 6 run only in a file the profile names, so the person records the link, merges, and runs setup mode again.
2. **The library,** when `design.library` is `linked` or `duplicated`: with a key list, check that one key from it imports (an import alone places nothing in the file); with none, check `get_libraries` that it is enabled in the file, and enabling it is a person's step.
3. **Variables:** from the theme export, else from the repo's token source (`kit.md`, Variables). Without a theme export, and with a library, import its variables and write only what it lacks (with a theme export, "Theme and library together" decides).
4. **Styles** bound to those variables: text styles from the typography variables, effect styles with bound colours.
5. **The base kit** from the profile's `components`: a main for each component the app's code already uses from that source, only those the library lacks. With a library the team owns ("The `@behivetech` library", **Owned**), build none of those either and name them in the handoff. With `components: none` build none; the kit grows with the screens.
6. **The audit** (Before handoff) on every page. The file is ready when raw paints, unstyled text and detached copies are zero.

What goes to Figma in setup, and in library use: token and variable names, the colour values of the theme file, component names and structure, and library names and keys; never personal data. It goes into the design file the profile names (or, in setup, the one the agent created for the profile, which the design runs then draw in), so the health-data rule of the diagrams adds nothing here.

Sharing the kit with another file is a person's step, because Figma gives an agent no way to do it: publishing the file as a library, and enabling a library in another file. Stop, and tell the person exactly what to click from setup-guides `figma.md` ("Publish the copy as a library", "Enable the library in a file"), then carry on with what does not depend on it.

Limits: how many variable modes a collection holds, and whether an agent may write to a file, depend on the plan and the seat, and writes are rate limited. Read Figma's current documentation before relying on any number: the variables and modes help pages, and the rate limits page of Figma's MCP server documentation (setup-guides `figma.md`, step 2, has its link). Check the plan with `whoami`. When a limit stops a step, stop with the steps that are done recorded, and say what the person can change (a seat, a plan, a wait).
