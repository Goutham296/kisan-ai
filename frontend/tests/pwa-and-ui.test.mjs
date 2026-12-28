import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const frontendRoot = path.resolve(import.meta.dirname, "..");

test("PWA manifest is valid, standalone, and all referenced PNG icons exist", () => {
  const manifestPath = path.join(frontendRoot, "public/manifest.webmanifest");
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));

  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.theme_color, "#0B2528");
  assert.equal(manifest.background_color, "#F8FAF7");
  assert.equal(manifest.start_url, "/");

  const sizes = new Set(manifest.icons.map((i) => i.sizes));
  assert.ok(sizes.has("192x192"), "Missing 192x192 icon");
  assert.ok(sizes.has("512x512"), "Missing 512x512 icon");
  assert.ok(
    manifest.icons.some((i) => i.purpose === "maskable"),
    "Missing maskable icon"
  );

  for (const icon of manifest.icons) {
    const filePath = path.join(frontendRoot, "public", icon.src.replace(/^\//, ""));
    const bytes = fs.readFileSync(filePath);
    // Verify PNG magic signature
    assert.deepEqual(bytes.subarray(0, 4), Buffer.from([0x89, 0x50, 0x4e, 0x47]));
    assert.ok(bytes.length > 500, `Icon ${icon.src} unexpectedly small`);
  }
});

test("Service Worker strictly never caches /api/* or non-GET requests", () => {
  const swSource = fs.readFileSync(path.join(frontendRoot, "public/sw.js"), "utf8");
  assert.ok(swSource.includes('request.method !== "GET"'), "SW must skip non-GET requests");
  assert.ok(swSource.includes('url.pathname.startsWith("/api/")'), "SW must never cache /api/*");
  assert.ok(swSource.includes("SKIP_WAITING"), "SW must support clean update activation");
});

test("index.html uses local Tailwind build (no CDN), Noto Sans Telugu, and PWA tags", () => {
  const html = fs.readFileSync(path.join(frontendRoot, "index.html"), "utf8");
  assert.equal(html.includes("cdn.tailwindcss.com"), false, "Must not load runtime Tailwind CDN");
  assert.ok(html.includes('lang="te"'), "Default HTML lang must be Telugu (te)");
  assert.ok(html.includes("Noto+Sans+Telugu"), "Must load Noto Sans Telugu font");
  assert.ok(html.includes('rel="manifest"'), "Must link web app manifest");
  assert.ok(html.includes('rel="apple-touch-icon"'), "Must include iOS touch icon");
});

test("Stitch emerald & warm ivory tokens and WCAG focus-visible styles are configured", () => {
  const tw = fs.readFileSync(path.join(frontendRoot, "tailwind.config.js"), "utf8");
  assert.ok(tw.includes("#003930"), "Missing Stitch primary emerald token");
  assert.ok(tw.includes("#0B2528"), "Missing Stitch header forest-slate token");
  assert.ok(tw.includes("#F8FAF7"), "Missing Stitch warm ivory surface token");

  const css = fs.readFileSync(path.join(frontendRoot, "src/index.css"), "utf8");
  assert.ok(css.includes(":focus-visible"), "Missing WCAG visible focus indicator");
  assert.ok(css.includes("prefers-reduced-motion"), "Missing reduced-motion accessibility rule");
});

test("PwaStatusBar handles offline warning, install prompt, iOS hint, and SW update", () => {
  const pwa = fs.readFileSync(
    path.join(frontendRoot, "src/components/PwaStatusBar.tsx"),
    "utf8"
  );
  assert.ok(pwa.includes("beforeinstallprompt"), "Missing install prompt handler");
  assert.ok(pwa.includes("navigator.onLine"), "Missing offline detection");
  assert.ok(pwa.includes("iosInstallHint"), "Missing iOS Add to Home Screen instructions");
  assert.ok(pwa.includes("SKIP_WAITING"), "Missing SW update trigger");
});
