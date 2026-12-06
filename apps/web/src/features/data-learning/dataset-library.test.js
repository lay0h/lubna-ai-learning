import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const catalog = JSON.parse(
  await readFile(new URL("./catalog.json", import.meta.url), "utf8")
);

test("candidate catalog has a stable identity and version", () => {
  assert.equal(catalog.dataset_id, "lubna-interest-collections");
  assert.ok(catalog.version);
  assert.equal(catalog.status, "candidate");
});

test("category IDs are unique and counts are non-negative", () => {
  const ids = catalog.categories.map(category => category.id);
  assert.equal(new Set(ids).size, ids.length);
  for (const category of catalog.categories) {
    assert.ok(category.label);
    assert.ok(Number.isInteger(category.image_count));
    assert.ok(category.image_count >= 0);
    assert.ok(Array.isArray(category.samples));
  }
});

test("candidate catalog does not claim classroom approval", () => {
  assert.notEqual(catalog.status, "approved");
});
