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

test("category IDs are unique and counts reconcile to catalog totals", () => {
  const ids = catalog.categories.map(category => category.id);
  assert.equal(new Set(ids).size, ids.length);
  assert.equal(catalog.categories.reduce((sum, item) => sum + item.image_count, 0), catalog.totals.images);
  for (const category of catalog.categories) {
    assert.ok(category.label);
    assert.ok(Number.isInteger(category.image_count));
    assert.ok(category.image_count >= 0);
    assert.ok(Array.isArray(category.samples));
  }
});

test("catalog examples have unique IDs, valid splits, and package-relative paths", () => {
  const samples = catalog.categories.flatMap(category => category.samples);
  const ids = samples.map(sample => sample.asset_id);
  assert.equal(new Set(ids).size, ids.length);
  for (const sample of samples) {
    assert.ok(sample.label);
    assert.ok(["train", "validation", "test"].includes(sample.split));
    assert.ok(sample.image_path.startsWith("data/splits/"));
  }
});

test("candidate assets are not represented as classroom-approved", () => {
  assert.equal(catalog.classroom_release_ready, false);
  assert.ok(catalog.categories.flatMap(category => category.samples)
    .every(sample => sample.usage_rights_status === "REVIEW_REQUIRED"
      && sample.approved_for_classroom_use === false));
});
