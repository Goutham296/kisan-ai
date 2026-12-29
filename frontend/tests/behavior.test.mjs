import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const srcDir = path.resolve(import.meta.dirname, "../src");

test("N2: StockEnquiryCard derives displayed and spoken stock strictly from verified DB items", () => {
  const code = fs.readFileSync(path.join(srcDir, "components/StockEnquiryCard.tsx"), "utf8");
  assert.ok(code.includes("buildVerifiedStockSummary(response.stock_enquiry_items"));
  assert.equal(
    code.includes("response.parsed.confirmation_te"),
    false,
    "StockEnquiryCard must NEVER display or speak model-written confirmation_te numbers"
  );
  assert.equal(
    code.includes("response.parsed.confirmation_en"),
    false,
    "StockEnquiryCard must NEVER display model-written confirmation_en numbers"
  );
});

test("C2 & C3: ConfirmationCard handles all parsed lines and never preselects fallback SKU for UNKNOWN", () => {
  const code = fs.readFileSync(path.join(srcDir, "components/ConfirmationCard.tsx"), "utf8");
  assert.ok(code.includes("parsed.items.map"), "Must map all parsed items, not only items[0]");
  assert.ok(code.includes('const initialSku = matched ? matched.sku : ""'), "UNKNOWN SKU must stay unselected");
  assert.ok(code.includes("if (!isSupportedMutation)"), "Unsupported intents must not show Confirm button");
});

test("C4 & N4: App keys ConfirmationCard by proposalId and guards against stale async parse replies", () => {
  const code = fs.readFileSync(path.join(srcDir, "App.tsx"), "utf8");
  assert.ok(code.includes("key={proposal.id}"), "ConfirmationCard must remount on every new proposal");
  assert.ok(code.includes("activeParseSeqRef"), "Must discard stale or post-logout async parse responses");
});

test("N3 & N6: VoiceRecorder stops microphone tracks on unmount and blocks rapid double-taps", () => {
  const code = fs.readFileSync(path.join(srcDir, "components/VoiceRecorder.tsx"), "utf8");
  assert.ok(code.includes("startingMicRef"), "Must guard against concurrent mic permission taps");
  assert.ok(code.includes("streamRef.current.getTracks().forEach"), "Must stop active tracks on unmount");
});

test("Bilingual TTS: ConfirmationCard & StockEnquiryCard use te-IN in Telugu mode and en-IN in English mode", () => {
  const conf = fs.readFileSync(path.join(srcDir, "components/ConfirmationCard.tsx"), "utf8");
  const stock = fs.readFileSync(path.join(srcDir, "components/StockEnquiryCard.tsx"), "utf8");
  assert.ok(conf.includes('utterance.lang = lang === "te" ? "te-IN" : "en-IN"'));
  assert.ok(conf.includes("parsed.confirmation_en"));
  assert.ok(stock.includes('utterance.lang = lang === "te" ? "te-IN" : "en-IN"'));
  assert.ok(stock.includes("new SpeechSynthesisUtterance(verifiedSummary)"));
});
