import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";

const translationsPath = path.resolve(
  import.meta.dirname,
  "../src/i18n/translations.ts"
);
const source = fs.readFileSync(translationsPath, "utf8");

function extractKeys(blockName) {
  const regex = new RegExp(`${blockName}:\\s*\\{([\\s\\S]*?)\\n  \\},`);
  const match = source.match(regex);
  assert.ok(match, `Could not find ${blockName} block in translations.ts`);
  const keys = [];
  for (const line of match[1].split("\n")) {
    const keyMatch = line.match(/^\s+([a-zA-Z0-9_]+):\s*"/);
    if (keyMatch) keys.push(keyMatch[1]);
  }
  return keys;
}

test("Telugu and English translation dictionaries have 100% key parity", () => {
  const teKeys = extractKeys("te");
  const enKeys = extractKeys("en");
  assert.ok(teKeys.length >= 60, `Expected >=60 translation keys, found ${teKeys.length}`);
  assert.deepEqual(teKeys, enKeys);
});

test("All five required Telugu primary navigation labels exist", () => {
  for (const label of ["హోమ్", "ఆర్డర్లు", "ప్యాకింగ్", "స్టాక్ వివరాలు", "నా షాపు"]) {
    assert.ok(source.includes(`"${label}"`), `Missing Telugu nav label: ${label}`);
  }
});

test("Shopkeeper-facing translations contain no developer jargon", () => {
  for (const forbidden of ["DB: sqlite", "GEMINI_API_KEY", "gemini-helium"]) {
    assert.equal(source.includes(forbidden), false, `Found forbidden tech jargon: ${forbidden}`);
  }
});
