# Checks for React Native

Read this when the diff holds a React Native or Expo component (a `View`, `Text`, `Pressable`, a `StyleSheet`, a native element from a third-party library), or a test that renders one. Walk every check below against it, like the headings in the main file.

## React Native is not the web

For every native component in the diff, check the web habit it relies on still holds on React Native, and that the test asserts on what the device renders.
- A raw string outside `Text` throws on a device: a `ReactNode` slot that can land in a `View` wraps strings, including those inside fragments and arrays. The test renderer does not throw, so assert with `getByText`.
- Nothing inherits from a `View`: `textAlign` and `color` set on a wrapper reach no `Text`, and an icon does not take its wrapper's color. Check the native plan puts them on the `Text` (or passes the tint to the icon), and assert on that element.
- A nested `Text` is virtual: its accessibility props are ignored and its text joins the parent's accessible name. Hide a glyph through the parent's `accessibilityLabel`, and test the name with `getByRole(…, { name })`.
- A third-party native element may read props from a shallow merge of `style` (react-native-svg's `Svg` takes width and height from `Object.assign({}, ...style)`), so a nested style array loses them. Flatten composed styles and assert on the host view.
- A panel capped by `maxHeight` with `overflow: hidden` that holds a caller-length list needs a scroll container, or the rest of the list cannot be reached.
