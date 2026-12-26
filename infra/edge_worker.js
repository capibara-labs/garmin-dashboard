// Cloudflare Worker (free plan) in front of ahilallevas.com: sends every request to the Cloud Run server next to the database.
// Route: ahilallevas.com/*   Fail mode: open. To go back: remove the route and set the DNS records to «DNS only».
// The app believes CF-Connecting-IP only from here (web/edge.py). Nothing is cached or stored here.
const ORIGIN = "ahi-la-llevas-faaxoxd3hq-uk.a.run.app";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.protocol === "http:") {
      url.protocol = "https:";
      return Response.redirect(url.toString(), 301);
    }
    url.hostname = ORIGIN;
    const forwarded = new Request(url, request);
    forwarded.headers.set("CF-Connecting-IP", request.headers.get("CF-Connecting-IP") || "");
    // redirects (sign-in, logout) belong to the browser, never followed here. `no-store`: Cloudflare must not store or re-date any answer
    // (with `cf.cacheTtl` it marked private pages as cacheable for 4 h: seen in the rehearsal of 2026-12-26)
    return fetch(forwarded, { redirect: "manual", cache: "no-store" });
  },
};
