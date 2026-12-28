# Old components and stylesheets

Read this when a change opens, edits, restyles or converts a component that is not a block (one with a `getClassName` call, a `.module.scss`, or its own way of styling), when a diff touches a `.module.scss`, or when you review one. A change that adds only new components, as blocks, does not need it.

## Components written before blocks

**Group:** `styling`. **Reason:** a repo moves to blocks one component at a time, and these rules keep that move out of every other change.

A component written before blocks builds its classes with `getClassName` and keeps its styles in a BEM `.module.scss`, or, in a repo that took up the house style after it had components, its own way (a CSS module, plain class names, a utility framework). A repo is not failed for having them.

**What "its own way" covers for a component that never had a `getClassName` call** (a CSS module that is not BEM, plain class names, a utility framework): everything about how it is styled, kept whole while a change edits it. That is how it builds its classes, the shape of its stylesheet, and the values that stylesheet already uses. Stylesheets and its "Fix what you open", below, and the token rule under Text, styles and tokens are written for the BEM `.module.scss` of a `getClassName` component and the blocks: they do not apply to such a component, and nobody raises them on it. A value a change adds to it uses the repo's design tokens where the repo has them, else the values the stylesheet already uses. Accessibility holds whatever its way, contrast included, in every repo. A component the change adds is still a block while `styling` is on.

- **New components are blocks; an old one stays as it is until it is converted.** A change that edits an old component keeps the way that component already builds its classes: they still come from its `getClassName` call, never from a string written by hand, and its stylesheet keeps the rules under Stylesheets, below. One that never had a `getClassName` call keeps the way it builds its classes now, and what the change adds to it is written that same way. That covers only the components a file already had. A component a change adds is a block, even when it goes into a file that holds old ones: never start a new component the old way. Reason: a new component written the old way is one more to convert later, and an old one rewritten in passing puts a restyle inside a feature's diff.
- **Converting is its own change, made with the converter.** `block convert <name>.module.scss` writes `<name>.block.ts` from the stylesheet, rewrites the component to `useBlock`, and deletes the stylesheet when all of it converted and nothing else still names it. Run it with `--dry-run` first, which prints the block and its report and writes nothing, because the converter was written for a pnpm workspace with one package per component, and the installed README lists where it still assumes that. Then deal with every line of the report: a rule it left in the stylesheet, a value it wrote under `web`, the `a11y` role it never sets. Convert when the issue asks for it, never in passing. Reason: the class names and selectors stay the same, so the page looks the same, but a conversion rewrites the component and its styles, and inside a feature's diff it hides the feature.
- **Nobody is asked to convert in passing.** An old component a change does not touch is never raised in review, and one a change does touch is not failed for being old. Name the ones you saw under Open questions; the human plans the conversions. Reason: a finding about code the change did not write cannot be fixed inside that change without widening it.

## Stylesheets

**Group:** `styling`. **Reason:** written one way, a stylesheet can be read and changed by someone who did not write it, and no rule wins by accident.

These are for the BEM `.module.scss` of a component that builds its classes with `getClassName`; a component that never had a `getClassName` call keeps its own stylesheet's shape (Components written before blocks). A new component has none: the builder writes its CSS, in the same selector shapes. Two hard rules. Neither has an "unless it is simpler" case, and a diff that breaks one is a must-fix in review.

- **One stylesheet per component, and it styles only that component.** The stylesheet is the component's own `.module.scss`; every class in it belongs to its own root block. Never style another component's classes, never add a second block to the file, never `@use` or `@import` another component's stylesheet. To make a child component look different, either give the child a prop (the child turns it into a modifier in its own stylesheet) or pass the child a `className` (one of the parent's own child classes) and style that class in the parent's file. Every component accepts `className` for this. Reason: cross-component selectors break the moment the other component changes, and nothing warns you. A repo may list a packaging exception by file (a package re-emitting the stylesheet of a component it renders); a new one is the human's decision.
- **A modifier is written one way.** Inside `&--modifier` there are exactly two kinds of block: `&.Root` for the root's own properties under the modifier (declarations, `&:hover`, `&::after`), and `.Root { &__child { … } }` for the children the modifier changes.

  ```scss
  .ComponentName {
    &__child {
      // child
    }

    &--md {
      &.ComponentName {
        // the root itself under the modifier
      }

      .ComponentName {
        &__child {
          // the child under the modifier
        }
      }
    }
  }
  ```

  Never `&--md &__child`, `&--md { .ComponentName__child {} }`, `&--md { &__child {} }`, a `.ComponentName--md …` rule outside the root block, or a declaration directly in `&--md`. One block per modifier: a new child goes into the block that is already there. Two modifiers together are a compound on the root (`&.ComponentName { &.ComponentName--other { … } }`). Pseudo-classes (`&:hover`) are states, not modifiers, and stay as they are; a state of the root under a modifier nests in the compound (`&--linked { &.ComponentName { &:hover { … } } }`, never `&--linked:hover`). A modifier named in a loop follows the same shape (`&--cols-#{$n} { &.ComponentName { … } }`). Reason: each modifier is one place listing everything it changes, a new child under it has an obvious home, and every modifier rule has the same specificity, so none wins by accident.
- **Fix what you open.** A BEM `.module.scss` of a `getClassName` component that you open for any reason and that is written another way is brought to this shape in the same change (the stylesheet of a component that never had a `getClassName` call is left in its own shape), with the same declarations on the same elements: compile it before and after and compare. Only the modifier's root rule changes, gaining a class from `&.Root`, so check that this did not change which rule wins, in the file and against any class a parent passes in. Reason: a file left half in the old shape teaches the next reader both, and the next change copies the wrong one.
- Where the repo has a check for these rules (such as a `check:scss` script), run it before handing off. Reason: a check finds the modifier a reader skims past.
