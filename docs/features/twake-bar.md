# Twake top bar

On a Twake Workplace, Meet shows the top bar of the platform (home button,
applications menu, help, account menu) above its pages when it is opened on its
own, outside the Twake shell. The bar is the `<twake-bar>` element of
[`@linagora/twake-standalone`](https://github.com/linagora/twake-libs/tree/main/packages/twake-standalone):
one script, rendered in its own shadow tree, so it brings no styles into Meet
and takes none from it.

## When it shows

1. The user is signed in on Meet, and the page is not framed. A framed Meet
   asks nothing: the Twake shell has its own bar, `/intents` and the SDK have
   none.
2. `POST /api/v1.0/stack-token/` gives a stack access token (see
   [the intent service](./intent-service.md)). The page makes the client of the
   platform from it, the Twake SDK, and loads the script of the bar.
3. `<twake-bar>` gets that client. It stands above every page, a call
   included, and Meet hides its own header, as it does in the Twake shell.

Without a stack token (a deployment that is not on Twake, a user without
instance, an id token the stack refuses), there is no bar and Meet keeps its
header. Logging out from the bar logs out of Meet.

## Deployment settings

The settings of [the intent service](./intent-service.md#deployment-settings)
for the stack token (scope and claim, id token, stack), and:

- **Permissions**: the token is the token of the Visio app of the instance.
  Its manifest must let the bar read `io.cozy.apps`, `io.cozy.settings` and the
  shortcuts of the home (`io.cozy.files`), as the manifest of Visio does.
- **Content Security Policy**: the script and its fonts are served by Meet
  itself, under `/assets/twake-standalone/`. The script is added by the page,
  which a `strict-dynamic` policy allows; the bar styles itself with `<style>`
  elements (`style-src 'unsafe-inline'`); the page calls the instance of the
  user, which `connect-src` must allow.

## Limits

- The stack token is asked at each page load, with the id token of the
  session: once that id token has expired, a page loaded in the same Meet
  session has no bar until the next sign-in.
- The app in the bar is Visio: its slug (`visio`), its icon and its text logo
  (`public/assets/twake/`, the text logo sized against the 22px wordmark of
  the bar).
