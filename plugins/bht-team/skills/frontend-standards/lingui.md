# Text with Lingui

Read this when the repo's i18n library is Lingui (`standards.i18n` names `lingui`, or names nothing and the app has no i18n library), and you set it up, add or change text, or extract or compile the catalogs.

## Text with Lingui

**Belongs to:** `standards.i18n`, like the text rule these steps carry out, and no group of `standards.off`: they apply when the key names `lingui`, or names nothing and the app has no i18n library. **Reason:** the text rule's own, in `SKILL.md`; this section is how to follow it with Lingui and holds no rule of its own.

Written from Lingui's documentation (https://lingui.dev: Installation and Setup, the React and the Next.js App Router tutorials, the Macros and the CLI reference) for Lingui 6.13, checked December 2026. Read the app's `@lingui/core` version first; on another major version, read those pages before relying on a step here. Lingui 6 needs Node 22.19 or newer.

**Set it up, once, in an app that has no i18n library yet:**

1. Install `@lingui/core` and `@lingui/react` as dependencies and `@lingui/cli` as a development dependency.
2. Add the macro plugin for the tool that compiles the app. Text is written with macros that the plugin rewrites at compile time. With the plugin missing the build can still pass, and the app then throws when it loads a file that imports a macro.
   - **Vite:** `@lingui/vite-plugin`, added as `lingui({ macroTransform: true })` in `vite.config.ts`. It transforms the macros itself, so no Babel or SWC plugin is needed.
   - **Next.js** (SWC, its default): `@lingui/swc-plugin`, added in the Next config as `experimental: { swcPlugins: [linguiMacroSwcPlugin()] }`, with `linguiMacroSwcPlugin` imported from `@lingui/swc-plugin/options`. Pick the plugin version that is compatible with the app's SWC (https://lingui.dev/ref/swc-plugin). Lingui's docs warn that it may not work in a Next.js app with the React Compiler turned on.
   - **Babel** (React Native, or an app with a Babel config of its own): `@lingui/babel-plugin-lingui-macro`, at the top of the `plugins` list.
3. Write `lingui.config.ts` beside `package.json`: `defineConfig` from `@lingui/cli` with `sourceLocale`, `locales` and `catalogs` (`path: "<rootDir>/src/locales/{locale}/messages"`, `include: ["src"]`). Catalogs are PO files unless the config says otherwise.
4. Add the scripts `"extract": "lingui extract"` and `"compile": "lingui compile --typescript"` (without the flag in a JavaScript app).
5. Give the components the catalog. In a client-rendered app, load and activate the locale on `i18n` from `@lingui/core` (`i18n.load(locale, messages)`, `i18n.activate(locale)`) and wrap the app in `<I18nProvider i18n={i18n}>` from `@lingui/react`. In a Next.js App Router app, follow https://lingui.dev/tutorials/react-rsc: the routes move under `app/[lang]`, every layout and every page sets the request's `i18n` with `setI18n` from `@lingui/react/server` before it renders, and a client component wraps the children in `I18nProvider`. An app that shows the source text in another locale has a catalog that was not compiled, loaded or activated.

**Write text with the macros:**

- In JSX, `Trans` from `@lingui/react/macro`: `<Trans>Message Inbox</Trans>`. Variables and inline elements go inside it (`<Trans>See all <a href="/unread">unread messages</a></Trans>`), so the sentence reaches the translator whole.
- In attributes and outside JSX, `t` from the `useLingui` macro, also from `@lingui/react/macro`: `const { t } = useLingui()`, then ``aria-label={t`Close`}``.
- A count uses `Plural`, `<Plural value={count} one="# message" other="# messages" />`, never a condition on the number.
- Never call `t` at module level: it returns the string for the locale that is active at that moment. Define the message there with `msg` from `@lingui/core/macro` and translate it where it is used, with `i18n._(message)`. `generateMetadata` in Next.js translates its strings the same way, from the request's `i18n`.

**Extract and compile:**

- After adding or changing text, run `lingui extract` (the `extract` script). It updates the catalog of every locale; commit the catalogs with the change. `lingui extract --clean` also drops the messages the code no longer has.
- `lingui compile` turns the catalogs into the files the app loads, and it runs before the app is built. The compiled files are build output: Lingui's docs suggest keeping them out of git and compiling in the build, so follow what the repo already does. With `@lingui/vite-plugin` the app imports the `.po` file and the plugin compiles it on the fly.
- Before handing off, run `lingui check sync`: it fails when the catalogs no longer match the code.
- The setup works when a string translated in a catalog other than the source locale's shows translated in the running app. A passing build does not prove it.
