---
name: nextjs
description: 'How to build a Next.js 16 app with the App Router correctly - file conventions, async params, server and client components and the "use client" boundary, Server Functions, data fetching and caching (Cache Components, "use cache", cacheLife, cacheTag, revalidateTag, updateTag), route handlers and proxy.ts, metadata, next/font and next/image, environment variables, and building and deploying on Vercel, including the v16 breaking changes. Applies only to a Next.js app: frontend loads it when the app it works in depends on next.'
user-invocable: false
---

# Next.js

Written from the official docs (https://nextjs.org/docs) for Next.js 16.4 with React 19 (checked November 2026). Read the app's `next` version in its `package.json` first. On another major version, read the official docs and its upgrade guide before relying on a rule here. The team's own rules (a block for each component's styles, the repo's i18n library for text, tokens, no CSS-in-JS) are in frontend-standards and apply here as the repo's profile sets them (`standards.off`, `standards.i18n`).

**This skill applies only to a Next.js app** (one whose `package.json` lists `next`). No agent preloads it: frontend loads it when the app it works in is one, because it is long, and wrong for an app on another framework.

## App Router

- `app/layout.tsx` is required and renders `<html>` and `<body>`. A folder becomes a route only when it has a `page` or `route` file.
- Special files nest in this order: `layout` > `template` > `error` > `loading` > `not-found` > `page`. Also `global-error`, `route`, `default`.
- Segments: `[slug]`, `[...slug]`, `[[...slug]]`. `(group)` folders leave the URL alone; two groups must not resolve to the same path. `_folder` is private. Parallel routes are `@slot` folders, and every slot needs a `default.tsx` or the build fails.
- `params` and `searchParams` are Promises: `const { slug } = await params`. Synchronous access was removed in 16 (codemod `next-async-request-api`). Type props with the generated helpers `PageProps<'/blog/[slug]'>`, `LayoutProps<'/dashboard'>`, `RouteContext<'/users/[id]'>` (made by `next dev`, `next build` or `next typegen`).
- `error.tsx` starts with `'use client'` and takes `error` and `retry()`. It doesn't catch its own segment's layout errors: `global-error.tsx` does, with its own `<html>` and `<body>` and no metadata.

## Server and client components

- Layouts and pages are Server Components. `'use client'` goes at the top of a file, above the imports, and everything that file imports or renders directly ships to the browser. Put it on small interactive leaves, never high in the tree.
- Props into a Client Component must be serializable: no plain functions (a Server Function is fine), no class instances. Render server UI inside a client one by passing it as `children` or another prop.
- Context doesn't work in Server Components: a `'use client'` provider takes `children` and sits as deep as it can. Wrap a third-party component that uses hooks but lacks the directive in your own `'use client'` file.
- `import 'server-only'` in a module that must never reach the browser (secrets, the database); `client-only` is its mirror. A server-only env var is an empty string in client code.
- Server Functions: `'use server'` at the top of an async function or of a file. They run over POST, called from `<form action>`, `formAction`, event handlers, or `startTransition`; `useActionState` gives pending state. A Client Component imports them from a `'use server'` file or gets them as props.
- **Check authentication and authorization inside every Server Function**: anyone can POST to it directly. `redirect()` throws, so revalidate before it.

## Data fetching and caching

Two models; find out which the app uses (`cacheComponents` in `next.config`).

- **Cache Components** (`cacheComponents: true`, top-level since 16.0; new `create-next-app` apps have it, upgraded apps opt in, and the docs ask for `partialPrefetching: true` beside it). Data is dynamic by default.
  - `'use cache'` on a file, a component or an async function caches it; its arguments and closed-over values are the key, and they and the result must be serializable.
  - Call `cacheLife('hours')` (or `seconds`, `minutes`, `days`, `weeks`, `max`, `default`) in every cached scope, and tag with `cacheTag()`, both from `next/cache` (no `unstable_` prefix in 16).
  - `cookies()`, `headers()` and `searchParams` can't be read inside `'use cache'`: read them outside and pass the values in. `'use cache: private'` and `'use cache: remote'` are the variants.
  - Uncached work and runtime APIs sit inside `<Suspense>`; without it, dev reports a blocking route. The static shell (Partial Prerendering) is the static and cached parts plus the Suspense fallbacks.
  - Before `Date.now()`, `Math.random()` or `crypto.randomUUID()` in a render, `await connection()` (from `next/server`) inside Suspense, or cache the result.
  - Segment configs `dynamic`, `revalidate`, `fetchCache`, `runtime` and `dynamicParams` error under Cache Components; remove them. `generateStaticParams` returns at least one entry.
  - The default `use cache` store is in memory: on serverless it may not survive between requests, and never across a deploy.
- **Without Cache Components:** `fetch` isn't cached unless you ask (`cache: 'force-cache'`, `next: { revalidate, tags }`); segment configs and `unstable_cache` still work.
- Either way: `cookies()`, `headers()` and `draftMode()` are awaited. After a write, `updateTag(tag)` (Server Actions only, read-your-writes), `revalidateTag(tag, 'max')` (the second argument is required in 16), or `revalidatePath(path)`; `refresh()` refreshes the client router.

## Route handlers and proxy

- `app/**/route.ts` exports `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`; a `route` can't share a folder with a `page`. Handlers aren't cached by default. Under Cache Components a `GET` that reads nothing runtime is prerendered; `'use cache'` goes in a helper, never on the handler.
- `middleware.ts` is deprecated: it's now `proxy.ts` exporting `proxy` (codemod `middleware-to-proxy`), one per project, in the root or `src/`. Proxy always runs on Node.js. Its `config.matcher` holds static strings; without one it runs on every request, assets included. Proxy is not where authorization lives: check it in the page, handler or Server Function too.

## Metadata

- Export `metadata` or `generateMetadata({ params, searchParams }, parent)`, never both in one segment, only from Server Components; share a fetch with React `cache`. Strings in metadata go through the repo's i18n library too (frontend-standards, "Text, styles and tokens"); with Lingui, translate them in `generateMetadata`, from the request's `i18n` ("Text with Lingui").
- File conventions: `favicon.ico`, `icon`, `apple-icon`, `opengraph-image`, `twitter-image`, `sitemap`, `robots`, static or code. Generated images use `ImageResponse` from `next/og` and export `size` and `contentType`; in 16 their `params` and `id` are Promises.

## Fonts and images

- `next/font/google` (`Roboto_Mono` for multi-word names) or `localFont` from `next/font/local`, called at module scope into a const. Fonts are downloaded at build and self-hosted. Use `variable: '--font-body'` and put `font.variable` on `<html>`, so the token sheet's font variables can read it. Non-variable fonts need `weight`.
- `next/image` needs `src` and `alt`, and `width` and `height` unless the image is a static import or uses `fill` (then give `sizes`). `priority` is deprecated in 16: `preload` for the known LCP image, `loading="eager"` to only stop lazy loading. Remote hosts go in `images.remotePatterns` (`images.domains` is deprecated). 16 changed defaults: `qualities: [75]`, `minimumCacheTTL` 4 hours, local IPs blocked.

## Environment variables

- Lookup stops at the first hit: `process.env`, `.env.$(NODE_ENV).local`, `.env.local` (skipped in test), `.env.$(NODE_ENV)`, `.env`. The files live in the app's root, even with `src/`; `.env.test` is committed, `.env*.local` never.
- `NEXT_PUBLIC_*` is inlined at `next build` and frozen; `process.env[name]` isn't inlined. Anything else is server-only, read at runtime after `await connection()`. `serverRuntimeConfig` and `publicRuntimeConfig` are gone. Tests and tooling load the files with `loadEnvConfig(process.cwd())` from `@next/env`.

## Build and deploy

- Node.js 20.9 or later, TypeScript 5.1 or later.
- Turbopack is the default for `next dev` and `next build`: drop `--turbopack`, and use `--webpack` only to opt out. A custom `webpack` config fails the build. `experimental.turbopack` is now top-level `turbopack`. `next dev` writes to `.next/dev`.
- `next lint` is gone and `next build` no longer lints: lint with ESLint directly (flat config). AMP and the `eslint` config key are gone too. `reactCompiler` is stable and off by default.
- Vercel detects Next.js and runs `next build`; anything beyond that is in Vercel's own docs. Other hosts: `next start`, Docker with `output: "standalone"`, or `output: "export"` with its limits.
- In a Turborepo, the build's `outputs` are `[".next/**", "!.next/cache/**", "!.next/dev/**"]` (turborepo skill).
- Upgrading from 15: run the official codemod (`@next/codemod@canary upgrade latest`) with the package runner of the repo's package manager, then read the official v16 upgrade guide for what the codemods can't change.
