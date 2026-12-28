# Checks for component and style code

Read this when the diff changes how a component's props, styles or class names are built or passed on (a wrapper, a spread of `{...rest}`, a conversion to a block, a convention check or converter that reads source code), or a module that a page or an iframe imports. Walk every check below against it, like the headings in the main file.

## What a source check can see

A check, converter or inference that reads source code decides from its syntax; for each rule, ask what other syntax produces the same result.
- An inline `style` or `className` built in a variable or a helper function and then spread escapes a syntax-only convention check. Read every spread object back to where it is built, not only object literals.
- An exemption or allowlist is scoped to the exact form that needs it and tied to the value's real source (the hook's own props), not its shape (`x.style`) or a whole class of files; when it takes several arguments, every argument must match, not any one.
- Values read as mutually exclusive because one union-typed key produces them stay exclusive only if no other key (a literal, a computed key, a spread) can produce the same values.
- After a strip or rename, grep for bare `#NNN` citations and for the org's own example names in skill `description` front matter, not only for the names in the acceptance grep: a bare issue number from another repo resolves to the wrong issue everywhere else. [planning-breakdown/SKILL.md]
- A conversion review that compared only the compiled CSS passed selector keys that reach another node: equal CSS proves the conversion kept the rules, not that the block styles only its own nodes, so read the block definition for keys that reach a descendant, a sibling or another component, and send each to the owning component (a prop, a variant, a child, its own component).

## Wrappers and rewrites keep what the caller had

When a change wraps a component, spreads the caller's props, or rebuilds how its output is made, list what the caller could set and see before, and check each still reaches the element.
- Spreading `{...rest}` and then the component's own props drops the caller's `accessibilityLabel`, handlers or `hitSlop`; spread defaults first, merge with `??`, or chain handlers.
- Wrapping a pressable in an outer `Pressable` forwards `disabled` and makes the inner one `accessible={false}`, or a disabled trigger still fires and screen readers find two buttons; a test changed to `getAllByRole(…)[0]` hides exactly this.
- A rewrite of how class names are built, a conversion to a block included, keeps every class the old code emitted, including the default variant's modifier that has no rule (a `Skeleton--text`, for example): a block gives a class only to a variant it declares, so declare that one empty, and compare the old and new output for the default props.

## What the page actually loads

- A module that imports or spreads every package of a library ships all of it to each client that imports the module, and to every iframe that boots it; trace each client import of a generated or "registry" module to what it pulls in. Desktop Chromium held such a page at 250 MB while iPhone WebKit killed it at ~2 GB.
