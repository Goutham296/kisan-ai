import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./index.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);

// Register safe app-shell Service Worker for PWA installability & update handling
const isProdBuild = Boolean((import.meta as ImportMeta & { env?: { PROD?: boolean } }).env?.PROD);
if ("serviceWorker" in navigator && isProdBuild) {
  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("/sw.js")
      .then((reg) => {
        if (reg.waiting) {
          window.dispatchEvent(new CustomEvent("kisan-sw-update", { detail: reg.waiting }));
        }
        reg.addEventListener("updatefound", () => {
          const worker = reg.installing;
          if (!worker) return;
          worker.addEventListener("statechange", () => {
            if (worker.state === "installed" && navigator.serviceWorker.controller) {
              window.dispatchEvent(new CustomEvent("kisan-sw-update", { detail: worker }));
            }
          });
        });
      })
      .catch(() => {
        // Ignore SW registration errors on restricted origins
      });
  });
}
