// Cloudflare `cf` CLI project configuration for the Fijera website.
//
// Staged locally only. Nothing here has been deployed. Follow
// website/CLOUDFLARE-DEPLOY.md, and deploy only with the owner's go-ahead.
//
// Keys follow https://developers.cloudflare.com/cf/projects/cloudflare-config/
// and the Wrangler-to-cf table at https://developers.cloudflare.com/cf/wrangler/reference/:
//   Wrangler `main`                    -> worker.entrypoint (string path is allowed)
//   Wrangler `compatibility_date`      -> worker.compatibilityDate
//   Wrangler `assets.binding`          -> worker.env.<NAME> = bindings.assets()
//   Wrangler `assets.run_worker_first`,
//            `assets.not_found_handling`,
//            `assets.html_handling`    -> worker.assets (camelCase keys)
//   Wrangler `routes` + custom_domain  -> worker.domains
//   Wrangler `assets.directory`        -> NOT in this file. cloudflare.config.ts has no
//                                         asset-directory field; it is a build setting
//                                         (`assetsDirectory` in a Wrangler-bundler
//                                         wrangler.config.ts). The asset source is
//                                         ./dist, built by `node website/scripts/build.mjs`.
//                                         See CLOUDFLARE-DEPLOY.md, "Asset directory".
//
// Loading this file needs the `cf` package (`import ... from "cf/config"`) and
// "type": "module" in website/package.json (already set). The Worker itself
// (worker/index.js) has no dependencies.

import { bindings, defineConfig } from "cf/config";

export default defineConfig({
  // Cloudflare account that holds the fijera.com and fijera.org zones.
  // CLOUDFLARE_ACCOUNT_ID takes precedence; a deploy fails if the two differ.
  accountId: "3b2898a5882a0c3a43e89cbdf9812c9a",

  worker: {
    name: "fijera-website",
    entrypoint: "./worker/index.js",
    compatibilityDate: "2026-12-01",

    env: {
      // Workers Static Assets binding, used as env.ASSETS in worker/index.js.
      ASSETS: bindings.assets(),
    },

    assets: {
      // The Worker runs before every asset lookup so it can redirect hosts,
      // refuse non-GET/HEAD methods, negotiate Markdown, and add headers.
      runWorkerFirst: true,
      // The Worker serves 404.html itself with status 404.
      notFoundHandling: "none",
      // Exact paths only; the Worker maps "/" and clean URLs to .html itself.
      htmlHandling: "none",
    },

    // Custom domains, attached when the Worker is deployed. Cloudflare creates
    // the DNS records; a hostname that already has an A, AAAA, or CNAME record
    // must be cleared first (see CLOUDFLARE-DEPLOY.md, "Custom domains").
    //   fijera.com      zone 9881b7edad7ef55f251ba4c6add91822  (canonical, serves the site)
    //   www.fijera.com  zone 9881b7edad7ef55f251ba4c6add91822  (301 -> https://fijera.com)
    //   fijera.org      zone 45dfa8062b60419107a4c6d453ed121d  (301 -> https://fijera.com)
    //   www.fijera.org  zone 45dfa8062b60419107a4c6d453ed121d  (301 -> https://fijera.com)
    // Routes are not needed. If routes were ever preferred, they would be
    // triggers.fetch({ pattern: "fijera.com/*", zone: "fijera.com" }) entries instead.
    domains: ["fijera.com", "www.fijera.com", "fijera.org", "www.fijera.org"],

    // Keep <name>.<subdomain>.workers.dev on for a pre-launch smoke test. The
    // Worker never redirects workers.dev hosts. Set to false after launch if
    // the preview URL should stop serving.
    workersDev: true,
  },
});
