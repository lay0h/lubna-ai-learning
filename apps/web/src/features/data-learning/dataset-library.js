const CATALOG_URL = new URL("./catalog.json", import.meta.url);
// Configure this base URL in the host to point at the extracted prepared-data package.
// Example: https://<approved-static-host>/T05_Dataset_Library/
const DATASET_ASSET_BASE_URL =
  document.querySelector('meta[name="lubna-dataset-base-url"]')?.content ??
  window.LUBNA_DATASET_BASE_URL ??
  "";

const state = { catalog: null, activeCategory: null, selected: new Set() };
const elements = {
  status: document.querySelector("#library-status"),
  categories: document.querySelector("#category-list"),
  categoryCount: document.querySelector("#category-count"),
  samples: document.querySelector("#sample-list"),
  selectionHelp: document.querySelector("#selection-help"),
  selectedCount: document.querySelector("#selected-count"),
  clear: document.querySelector("#clear-selection"),
  confirm: document.querySelector("#confirm-selection")
};

function text(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = value ?? "";
  return node;
}

function renderCategories() {
  elements.categories.replaceChildren();
  const categories = state.catalog.categories ?? [];
  elements.categoryCount.textContent = `${categories.length} topics`;
  for (const category of categories) {
    const button = text("button", "category-card");
    button.type = "button";
    button.setAttribute("aria-pressed", String(category.id === state.activeCategory));
    button.append(
      text("span", "category-card__name", category.label),
      text("span", "category-card__count", `${category.image_count} images`)
    );
    button.addEventListener("click", () => {
      state.activeCategory = category.id;
      renderCategories();
      renderSamples();
    });
    elements.categories.append(button);
  }
}

function renderSamples() {
  elements.samples.replaceChildren();
  const category = state.catalog.categories.find(item => item.id === state.activeCategory);
  if (!category) {
    elements.samples.append(text("p", "empty-state", "Choose a topic to see its labeled images."));
    return;
  }
  elements.selectionHelp.textContent = `${category.label} · ${category.samples.length} catalog examples shown`;
  if (!category.samples.length) {
    elements.samples.append(text("p", "empty-state", "No sample records are available for this topic."));
    return;
  }
  for (const sample of category.samples) {
    const card = text("article", "sample-card");
    const label = text("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = state.selected.has(sample.asset_id);
    checkbox.addEventListener("change", () => {
      checkbox.checked ? state.selected.add(sample.asset_id) : state.selected.delete(sample.asset_id);
      renderSelection();
    });
    const content = document.createElement("span");
    const imageUrl = sample.preview_url ??
      (DATASET_ASSET_BASE_URL && sample.image_path
        ? new URL(sample.image_path, DATASET_ASSET_BASE_URL.endsWith("/")
            ? DATASET_ASSET_BASE_URL
            : DATASET_ASSET_BASE_URL + "/").href
        : "");
    if (imageUrl) {
      const image = document.createElement("img");
      image.src = imageUrl;
      image.alt = sample.label ?? category.label;
      image.loading = "lazy";
      image.onerror = () => image.replaceWith(text("span", "sample-placeholder", "Preview unavailable"));
      content.append(image);
    } else {
      content.append(text("span", "sample-placeholder", "Image preview needs a configured dataset asset host"));
    }
    content.append(
      text("span", "sample-meta", sample.label),
      text("span", "sample-meta", `Split: ${sample.split}`),
      text("span", "sample-meta", `Asset: ${sample.asset_id}`)
    );
    label.append(checkbox, content);
    card.append(label);
    elements.samples.append(card);
  }
}

function renderSelection() {
  const count = state.selected.size;
  elements.selectedCount.textContent = `${count} selected`;
  elements.clear.disabled = count === 0;
  elements.confirm.disabled = count === 0;
}

async function loadCatalog() {
  try {
    const response = await fetch(CATALOG_URL);
    if (!response.ok) throw new Error(`Catalog request failed (${response.status})`);
    state.catalog = await response.json();
    state.activeCategory = state.catalog.categories?.[0]?.id ?? null;
    elements.status.textContent = `Candidate catalog ${state.catalog.version} loaded. Classroom use is not approved; samples are for integration preview only.`;
    renderCategories();
    renderSamples();
    renderSelection();
  } catch (error) {
    elements.status.textContent = "Dataset catalog could not be loaded. Check that catalog.json exists beside this page.";
    elements.samples.append(text("p", "empty-state", error.message));
  }
}

elements.clear.addEventListener("click", () => {
  state.selected.clear();
  renderSamples();
  renderSelection();
});
elements.confirm.addEventListener("click", () => {
  const selectedAssets = state.catalog.categories
    .flatMap(category => category.samples)
    .filter(sample => state.selected.has(sample.asset_id));
  const detail = {
    dataset_id: state.catalog.dataset_id,
    dataset_version: state.catalog.version,
    release_status: state.catalog.status,
    classroom_release_ready: state.catalog.classroom_release_ready,
    selected_asset_ids: selectedAssets.map(sample => sample.asset_id),
    selected_assets: selectedAssets
  };
  window.dispatchEvent(new CustomEvent("lubna:dataset-selected", { detail, bubbles: true }));
  elements.status.textContent = `${detail.selected_asset_ids.length} candidate samples selected. The host must enforce the dataset release gate before classroom use.`;
});

loadCatalog();