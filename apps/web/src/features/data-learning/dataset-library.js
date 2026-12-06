import { validateCatalog, selectionDetail, samplePage } from "./catalog-model.js";

const CATALOG_URL = new URL("./catalog.json", import.meta.url);
const configuredBase = document.querySelector('meta[name="lubna-dataset-base-url"]')?.content || window.LUBNA_DATASET_BASE_URL || "";
const assetBase = configuredBase ? new URL(configuredBase.endsWith("/") ? configuredBase : configuredBase + "/", document.baseURI) : null;
const state = { catalog: null, category: null, label: "", page: 0, selected: new Set() };
const byId = id => document.getElementById(id);
const elements = {
  status: byId("library-status"), categories: byId("category-list"), categoryCount: byId("category-count"),
  samples: byId("sample-list"), help: byId("selection-help"), selectedCount: byId("selected-count"),
  clear: byId("clear-selection"), confirm: byId("confirm-selection"), filter: byId("class-filter"),
  previous: byId("previous-page"), next: byId("next-page"), pageStatus: byId("page-status")
};
function text(tag, cls, value) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (value != null) node.textContent = value;
  return node;
}
function renderSelection() {
  const count = state.selected.size;
  elements.selectedCount.textContent = `${count} صورة مختارة`;
  elements.clear.disabled = count === 0;
  elements.confirm.disabled = count === 0;
}
function renderCategories() {
  elements.categories.replaceChildren();
  elements.categoryCount.textContent = `${state.catalog.categories.length} مجموعات`;
  for (const group of state.catalog.categories) {
    const button = text("button", "category-card");
    button.type = "button";
    button.setAttribute("aria-pressed", String(group.id === state.category));
    button.append(text("span", "category-card__name", group.label), text("span", "category-card__count", `${group.train_count} صورة تدريب`));
    button.addEventListener("click", () => {
      state.category = group.id; state.label = ""; state.page = 0;
      renderCategories(); renderFilter(); renderSamples();
    });
    elements.categories.append(button);
  }
}
function currentGroup() { return state.catalog.categories.find(group => group.id === state.category); }
function renderFilter() {
  const labels = new Map(currentGroup().samples.map(sample => [sample.label, sample.label_ar]));
  elements.filter.replaceChildren(new Option("كل الفئات", ""));
  for (const [key, label] of labels) elements.filter.append(new Option(label, key));
  elements.filter.value = state.label;
  elements.filter.disabled = false;
}
function renderSamples() {
  const group = currentGroup();
  const result = samplePage(group, state.label, state.page);
  state.page = result.page;
  elements.samples.replaceChildren();
  elements.help.textContent = `${group.label} · ${result.total} صورة متاحة للاختيار${state.catalog.catalog_mode === "preview" ? " (معاينة)" : ""}`;
  elements.pageStatus.textContent = `صفحة ${result.page + 1} من ${result.pages}`;
  elements.previous.disabled = result.page === 0;
  elements.next.disabled = result.page + 1 >= result.pages;
  for (const [i, sample] of result.samples.entries()) {
    const card = text("article", "sample-card");
    const label = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = state.selected.has(sample.asset_id);
    checkbox.setAttribute("aria-label", `${sample.label_ar}، صورة ${state.page * 24 + i + 1}`);
    checkbox.addEventListener("change", () => {
      checkbox.checked ? state.selected.add(sample.asset_id) : state.selected.delete(sample.asset_id);
      renderSelection();
    });
    const content = text("span", "sample-content");
    if (assetBase) {
      const image = document.createElement("img");
      image.src = new URL(sample.image_path, assetBase).href;
      image.alt = sample.label_ar; image.loading = "lazy";
      image.onerror = () => image.replaceWith(text("span", "sample-placeholder", "الصورة غير متاحة"));
      content.append(image);
    } else {
      content.append(text("span", "sample-placeholder", "شغّل خادم البيانات المحلي لعرض الصورة"));
    }
    content.append(text("span", "sample-meta", sample.label_ar));
    label.append(checkbox, content); card.append(label); elements.samples.append(card);
  }
}
elements.filter.addEventListener("change", () => { state.label = elements.filter.value; state.page = 0; renderSamples(); });
elements.previous.addEventListener("click", () => { state.page--; renderSamples(); });
elements.next.addEventListener("click", () => { state.page++; renderSamples(); });
elements.clear.addEventListener("click", () => { state.selected.clear(); renderSamples(); renderSelection(); });
elements.confirm.addEventListener("click", () => {
  const detail = selectionDetail(state.catalog, state.selected);
  window.dispatchEvent(new CustomEvent("lubna:dataset-selected", { detail, bubbles: true }));
  elements.status.textContent = `تم اختيار ${detail.selected_asset_ids.length} صورة تدريب. هذه نسخة تطويرية.`;
});
async function loadCatalog() {
  try {
    const response = await fetch(CATALOG_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.catalog = validateCatalog(await response.json());
    state.category = state.catalog.categories[0].id;
    elements.status.textContent = "نسخة تجريبية للتطوير؛ لم تعتمد للاستخدام الصفي.";
    renderCategories(); renderFilter(); renderSamples(); renderSelection();
  } catch (error) {
    elements.status.textContent = "تعذّر تحميل مكتبة البيانات. تحقق من إعدادات التشغيل.";
    console.error(error);
  }
}
loadCatalog();
