import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { validateCatalog, selectionDetail, samplePage, PAGE_SIZE } from "./catalog-model.js";
const catalog = JSON.parse(await readFile(new URL("./catalog.json", import.meta.url), "utf8"));
const all = catalog.categories.flatMap(group => group.samples);
test("V2 preview catalog identity, totals and release gate", () => {
  assert.equal(validateCatalog(catalog), catalog);
  assert.equal(catalog.version, "2.0.0-candidate");
  assert.deepEqual(catalog.totals, { images: 3320, train: 2324, validation: 498, test: 498 });
  assert.equal(catalog.catalog_mode, "preview");
  assert.equal(all.length, 80);
  assert.equal(new Set(all.map(x => x.label)).size, 10);
  assert.equal(all[0].usage_rights_status, "SOURCE_LICENSE_DECLARED");
  assert.equal(all[0].approved_for_classroom_use, true);
  assert.ok(all.every(x => x.source_license && x.license_url && x.attribution && x.license_obligations));
  for (const label of new Set(all.map(x => x.label))) assert.equal(all.filter(x => x.label === label).length, 8);
});
test("reject evaluation assets, duplicate IDs, invalid paths and missing license approval", () => {
  for (const mutation of [
    c => c.categories[0].samples[0].split = "test",
    c => c.categories[0].samples[1] = c.categories[0].samples[0],
    c => c.categories[0].samples[0].image_path = "../private.jpg",
    c => c.categories[0].samples[0].approved_for_classroom_use = false,
    c => c.categories[0].samples[0].usage_rights_status = "REVIEW_REQUIRED",
    c => c.categories[0].samples[0].license_url = "",
    c => c.version = "1.0.0-candidate",
    c => c.catalog_mode = "full"
  ]) {
    const invalid = structuredClone(catalog); mutation(invalid);
    assert.throws(() => validateCatalog(invalid));
  }
});
test("exact student selection and unchanged browser event contract", () => {
  const ids = [all[1].asset_id, all[9].asset_id];
  const result = selectionDetail(catalog, ids);
  assert.deepEqual(result.selected_asset_ids, ids);
  assert.deepEqual(result.selected_assets, [all[1], all[9]]);
  assert.equal(result.dataset_version, catalog.version);
  assert.equal(result.classroom_release_ready, false);
  assert.throws(() => selectionDetail(catalog, ["unknown"]));
  assert.throws(() => selectionDetail(catalog, []));
  assert.notDeepEqual(selectionDetail(catalog, [all[2].asset_id]).selected_asset_ids, ids);
});
test("class filter and pagination", () => {
  const sports = catalog.categories.find(x => x.id === "sports-balls");
  assert.equal(samplePage(sports, "", 0).samples.length, PAGE_SIZE);
  assert.equal(samplePage(sports, "", 1).samples.length, 8);
  assert.equal(samplePage(sports, "", 99).page, 1);
  const filtered = samplePage(sports, "football", 0);
  assert.equal(filtered.samples.length, 8);
  assert.ok(filtered.samples.every(x => x.label === "football"));
});
