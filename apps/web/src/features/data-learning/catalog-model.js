export const PAGE_SIZE = 24;
export const DATASET_ID = "lubna-interest-collections";
export const VERSION = "2.0.0-candidate";
export const MANIFEST_SHA = "fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e";

export function validateCatalog(catalog) {
  const fail = () => { throw new Error("Invalid T05 candidate catalog"); };
  if (catalog?.dataset_id !== DATASET_ID || catalog.version !== VERSION ||
      catalog.manifest_sha256 !== MANIFEST_SHA || catalog.status !== "candidate" ||
      catalog.classroom_release_ready !== false || !["preview", "full"].includes(catalog.catalog_mode)) fail();
  if (!catalog.totals || !["images", "train", "validation", "test"].every(k => Number.isInteger(catalog.totals[k]) && catalog.totals[k] > 0) ||
      catalog.totals.images !== catalog.totals.train + catalog.totals.validation + catalog.totals.test ||
      !Array.isArray(catalog.categories) || !catalog.categories.length) fail();
  const categories = new Set();
  const ids = new Set();
  let images = 0, training = 0;
  for (const group of catalog.categories) {
    if (!group.id || !group.label || categories.has(group.id) || !Number.isInteger(group.image_count) ||
        !Number.isInteger(group.train_count) || group.train_count < 1 || group.train_count > group.image_count ||
        !Array.isArray(group.samples) || !group.samples.length || group.samples.length > group.train_count ||
        (catalog.catalog_mode === "full" && group.samples.length !== group.train_count)) fail();
    categories.add(group.id);
    images += group.image_count;
    training += group.train_count;
    for (const sample of group.samples) {
      if (!/^[0-9a-f]{24}$/.test(sample.asset_id) || ids.has(sample.asset_id) ||
          !/^[a-z_]+$/.test(sample.label) || !sample.label_ar || sample.split !== "train" ||
          sample.image_path !== `data/splits/train/${sample.label}/${sample.asset_id}.jpg` ||
          !/^[0-9a-f]{64}$/.test(sample.sha256) || sample.usage_rights_status !== "SOURCE_LICENSE_DECLARED" ||
          sample.approved_for_classroom_use !== true || !sample.source_license ||
          !/^https:\/\//.test(sample.license_url || "") || !sample.attribution ||
          !sample.license_obligations) fail();
      ids.add(sample.asset_id);
    }
  }
  if (images !== catalog.totals.images || training !== catalog.totals.train) fail();
  return catalog;
}

export function selectionDetail(catalog, selectedIds) {
  validateCatalog(catalog);
  const selected = new Set(selectedIds);
  const assets = catalog.categories.flatMap(group => group.samples).filter(sample => selected.has(sample.asset_id));
  if (assets.length !== selected.size || !assets.length) throw new Error("Select valid training assets");
  return {
    dataset_id: catalog.dataset_id,
    dataset_version: catalog.version,
    release_status: catalog.status,
    classroom_release_ready: catalog.classroom_release_ready,
    selected_asset_ids: assets.map(sample => sample.asset_id),
    selected_assets: assets
  };
}

export function samplePage(group, label, page) {
  const matching = group.samples.filter(sample => !label || sample.label === label);
  const pages = Math.max(1, Math.ceil(matching.length / PAGE_SIZE));
  const current = Math.max(0, Math.min(page, pages - 1));
  return { samples: matching.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE), total: matching.length, page: current, pages };
}
