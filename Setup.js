(() => {
  const productAssets = new Map([
    ["truck-precision-180", {
      description: "Un truck de précision pensé pour garder une trajectoire stable.",
      photoLabel: "Photo du truck"
    }],
    ["truck-carve-165", {
      description: "Un réglage plus agile pour les virages et les courbes serrées.",
      photoLabel: "Photo du truck"
    }],
    ["board-drop-38", {
      description: "Plateau abaissé pour une position stable et un centre de gravité bas.",
      photoLabel: "Photo du board"
    }],
    ["board-topmount-36", {
      description: "Plateau réactif avec un montage classique sur le dessus.",
      photoLabel: "Photo du board"
    }],
    ["grip-coarse", {
      description: "Grain prononcé pour un maintien ferme des pieds.",
      photoLabel: "Photo du grip"
    }],
    ["grip-fine", {
      description: "Surface plus fine pour une sensation de contact uniforme.",
      photoLabel: "Photo du grip"
    }]
  ]);
  const filterContainer = document.getElementById("category-filters");
  const categories = Array.from(filterContainer.querySelectorAll(".category-filter")).map((button) => ({
    slug: button.dataset.category,
    label: button.textContent.trim(),
    button
  }));
  const searchInput = document.getElementById("product-search");
  const productGrid = document.getElementById("product-grid");
  const catalogTitle = document.getElementById("catalog-title");
  const productCount = document.getElementById("product-count");
  const catalogStatus = document.getElementById("wheel-catalog-status");
  const sortCriterion = document.getElementById("product-sort-criteria");
  const sortDirection = document.getElementById("product-sort-direction");
  const filterControls = document.getElementById("category-filter-controls");
  const filterGroups = ["general", "advanced"].map((key) => ({
    key,
    element: document.getElementById(`${key}-filter-group`),
    summary: document.querySelector(`#${key}-filter-group > summary`),
    container: document.getElementById(`${key}-category-filters`)
  }));
  const resetCategoryFilters = document.getElementById("reset-category-filters");
  let activeCategory = null;
  let activeCategoryData = null;
  let activeProducts = [];
  let activeFilters = [];
  let categoryLoadId = 0;

  function formatValue(value, unit) {
    if (typeof value === "number") {
      const formatted = value.toLocaleString("fr-FR", { maximumFractionDigits: 2 });
      return unit ? `${formatted} ${unit}` : formatted;
    }
    if (typeof value === "boolean") return value ? "Oui" : "Non";
    return value == null ? "" : String(value);
  }

  function displayFieldLabel(field) {
    return field.unit ? field.label.replace(/\s*\([^()]*\)\s*$/, "") : field.label;
  }

  function uniqueValues(values) {
    return [...new Map(values.filter((value) => value != null && value !== "")
      .map((value) => [`${typeof value}:${String(value)}`, value])).values()];
  }

  function createFilterResetButton(label, onReset) {
    const button = document.createElement("button");
    button.className = "wheel-filter-reset";
    button.type = "button";
    button.textContent = "Reset";
    button.setAttribute("aria-label", `Réinitialiser ${label}`);
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      onReset();
    });
    return button;
  }

  function updateFilterState(group, isModified) {
    group.classList.toggle("is-modified", isModified);
  }

  function createRangeFilter(container, field, values) {
    const min = Math.min(...values);
    const max = Math.max(...values);
    if (min >= max) return false;

    const decimalPlaces = Math.min(3, values.reduce((maximum, value) => {
      const decimal = String(value).split(".")[1];
      return Math.max(maximum, decimal ? decimal.length : 0);
    }, 0));
    const step = Math.pow(10, -decimalPlaces);
    const group = document.createElement("details");
    group.className = "wheel-filter-group";
    const summary = document.createElement("summary");
    summary.append(document.createTextNode(field.label));
    const current = document.createElement("span");
    current.className = "wheel-filter-current";
    summary.append(current);

    const controls = document.createElement("div");
    controls.className = "wheel-range-controls";
    const rangeValues = document.createElement("div");
    rangeValues.className = "wheel-range-values";
    const minInput = document.createElement("input");
    const maxInput = document.createElement("input");
    [minInput, maxInput].forEach((input, index) => {
      input.type = "range";
      input.min = String(min);
      input.max = String(max);
      input.step = String(step);
      input.value = String(index === 0 ? min : max);
      input.setAttribute("aria-label", `${index === 0 ? "Minimum" : "Maximum"} ${field.label}`);
    });

    const makeRangeLabel = (labelText, input) => {
      const label = document.createElement("label");
      label.className = "wheel-range-label";
      const labelName = document.createElement("span");
      labelName.textContent = labelText;
      const output = document.createElement("output");
      output.textContent = formatValue(Number(input.value), field.unit);
      label.append(labelName, output);
      return { label, output };
    };

    const minRange = makeRangeLabel("Min", minInput);
    const maxRange = makeRangeLabel("Max", maxInput);
    rangeValues.append(minRange.label, maxRange.label);
    const range = document.createElement("div");
    range.className = "wheel-dual-range";
    const rangeTrack = document.createElement("div");
    rangeTrack.className = "wheel-range-track";
    rangeTrack.setAttribute("aria-hidden", "true");
    range.append(rangeTrack, minInput, maxInput);
    minInput.style.zIndex = "2";
    maxInput.style.zIndex = "3";

    const updateSummary = () => {
      current.textContent = `${formatValue(Number(minInput.value), field.unit)} – ${formatValue(Number(maxInput.value), field.unit)}`;
    };
    const updateRange = (changedInput) => {
      if (changedInput === minInput && Number(maxInput.value) < Number(minInput.value)) {
        maxInput.value = minInput.value;
      }
      if (changedInput === maxInput && Number(minInput.value) > Number(maxInput.value)) {
        minInput.value = maxInput.value;
      }
      changedInput.style.zIndex = "3";
      (changedInput === minInput ? maxInput : minInput).style.zIndex = "2";
      minRange.output.textContent = formatValue(Number(minInput.value), field.unit);
      maxRange.output.textContent = formatValue(Number(maxInput.value), field.unit);
      range.style.setProperty("--range-start", `${((Number(minInput.value) - min) / (max - min)) * 100}%`);
      range.style.setProperty("--range-end", `${((Number(maxInput.value) - min) / (max - min)) * 100}%`);
      updateSummary();
      updateFilterState(group, Number(minInput.value) !== min || Number(maxInput.value) !== max);
      renderProducts();
    };
    minInput.addEventListener("input", () => updateRange(minInput));
    maxInput.addEventListener("input", () => updateRange(maxInput));

    const resetButton = createFilterResetButton(field.label, () => {
      minInput.value = String(min);
      maxInput.value = String(max);
      updateRange(minInput);
    });
    controls.append(rangeValues, resetButton, range);
    group.append(summary, controls);
    container.append(group);
    activeFilters.push({ key: field.key, type: "range", minInput, maxInput, min, max });
    range.style.setProperty("--range-start", "0%");
    range.style.setProperty("--range-end", "100%");
    updateSummary();
    return true;
  }

  function createChoiceFilter(container, field, values, allowSingleValue = false) {
    const options = uniqueValues(values);
    if (!options.length || (!allowSingleValue && options.length < 2)) return false;

    const group = document.createElement("details");
    group.className = "wheel-filter-group";
    const summary = document.createElement("summary");
    summary.append(document.createTextNode(field.label));
    const current = document.createElement("span");
    current.className = "wheel-filter-current";
    current.textContent = "Toutes";
    summary.append(current);

    const select = document.createElement("select");
    select.setAttribute("aria-label", `Filtrer par ${field.label}`);
    select.add(new Option("Toutes les valeurs", ""));
    options.forEach((value) => {
      const key = `${typeof value}:${String(value)}`;
      select.add(new Option(formatValue(value, field.unit), key));
    });
    const resetButton = createFilterResetButton(field.label, () => {
      select.value = "";
      current.textContent = "Toutes";
      updateFilterState(group, false);
      renderProducts();
    });
    select.addEventListener("change", () => {
      current.textContent = select.selectedIndex > 0 ? select.selectedOptions[0].textContent : "Toutes";
      updateFilterState(group, Boolean(select.value));
      renderProducts();
    });
    const content = document.createElement("div");
    content.className = "wheel-filter-content";
    content.append(select, resetButton);
    group.append(summary, content);
    container.append(group);
    activeFilters.push({ key: field.key, type: "choice", select });
    return true;
  }

  function createEmptyFilter(container, field) {
    const group = document.createElement("details");
    group.className = "wheel-filter-group";
    const summary = document.createElement("summary");
    summary.textContent = field.label;
    const select = document.createElement("select");
    select.disabled = true;
    select.setAttribute("aria-label", `Filtrer par ${field.label}`);
    select.add(new Option("Aucune valeur renseignée", ""));
    const content = document.createElement("div");
    content.className = "wheel-filter-content";
    content.append(select);
    group.append(summary, content);
    container.append(group);
  }

  function renderCategoryControls(data) {
    activeFilters = [];
    filterGroups.forEach((group) => {
      group.container.replaceChildren();
      group.summary.textContent = data.groups?.[group.key]
        || (group.key === "general" ? "Paramètres généraux" : "Paramètres avancés");
    });

    data.fields.forEach((field) => {
      if (["id", "description", "image_file"].includes(field.key)) return;
      const values = data.items.map((item) => item.values[field.key])
        .filter((value) => value != null && value !== "");
      const group = filterGroups.find((candidate) => candidate.key === field.group) || filterGroups[0];
      if (!values.length) {
        createEmptyFilter(group.container, field);
        return;
      }
      if (field.type === "number") {
        if (!createRangeFilter(group.container, field, values)) {
          createChoiceFilter(group.container, field, values, true);
        }
      } else {
        createChoiceFilter(group.container, field, values, true);
      }
    });

    filterGroups.forEach((group) => {
      group.element.hidden = group.container.childElementCount === 0;
    });
    filterControls.disabled = activeFilters.length === 0;
    resetCategoryFilters.disabled = activeFilters.length === 0;
  }

  function renderSortOptions(data) {
    sortCriterion.replaceChildren(new Option("Choisir un critère", ""));
    const optionsByGroup = new Map(filterGroups.map((group) => [group.key, []]));
    data.fields.forEach((field) => {
      if (["id", "description", "image_file"].includes(field.key)) return;
      const hasValues = data.items.some((item) => {
        const value = item.values[field.key];
        return value != null && value !== "";
      });
      const groupKey = optionsByGroup.has(field.group) ? field.group : "general";
      optionsByGroup.get(groupKey).push({ field, hasValues });
    });
    filterGroups.forEach((group) => {
      const options = optionsByGroup.get(group.key);
      if (!options.length) return;
      const optionGroup = document.createElement("optgroup");
      optionGroup.label = data.groups?.[group.key]
        || (group.key === "general" ? "Paramètres généraux" : "Paramètres avancés");
      options.forEach(({ field, hasValues }) => {
        const option = new Option(field.label, field.key);
        option.disabled = !hasValues;
        optionGroup.append(option);
      });
      sortCriterion.add(optionGroup);
    });
    sortCriterion.disabled = sortCriterion.options.length < 2;
    sortDirection.value = "asc";
    sortDirection.disabled = sortCriterion.disabled;
  }

  function matchesFilters(product) {
    return activeFilters.every((filter) => {
      const value = product.values[filter.key];
      if (filter.type === "range") {
        const min = Number(filter.minInput.value);
        const max = Number(filter.maxInput.value);
        if (typeof value !== "number") return min <= filter.min && max >= filter.max;
        return value >= min && value <= max;
      }
      if (!filter.select.value) return true;
      return `${typeof value}:${String(value)}` === filter.select.value;
    });
  }

  function resetCategoryFilterValues() {
    activeFilters.forEach((filter) => {
      if (filter.type === "range") {
        filter.minInput.value = String(filter.min);
        filter.maxInput.value = String(filter.max);
        filter.minInput.dispatchEvent(new Event("input", { bubbles: true }));
      } else {
        filter.select.value = "";
        filter.select.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
  }

  function renderFilters() {
    categories.forEach((category) => {
      category.button.setAttribute("aria-pressed", String(category.slug === (activeCategory && activeCategory.slug)));
    });
  }

  function isScoreField(field, data) {
    if (field.type !== "number" || field.unit) return false;
    const values = data.items.map((item) => item.values[field.key])
      .filter((value) => typeof value === "number");
    return values.length > 0 && values.every((value) => value >= 0 && value <= 10);
  }

  function createProduct(data, item, wheelAssets) {
    const values = item.values;
    const asset = wheelAssets.get(item.id) || productAssets.get(item.id) || {};
    const brand = values.marque;
    const model = values.modele;
    const name = values.nom || values.name || [brand, model].filter(Boolean).join(" ") || item.id;
    const scoreFields = data.fields.filter((field) => isScoreField(field, data));
    const scoreKeys = new Set(scoreFields.map((field) => field.key));
    const identityKeys = new Set(["id", "nom", "name", "marque", "modele", "description", "image_file"]);
    const details = data.fields
      .filter((field) => !identityKeys.has(field.key) && !scoreKeys.has(field.key))
      .filter((field) => values[field.key] != null && values[field.key] !== "")
      .map((field) => [displayFieldLabel(field), formatValue(values[field.key], field.unit)]);
    const metrics = scoreFields
      .filter((field) => typeof values[field.key] === "number")
      .map((field) => [field, values[field.key]]);

    return {
      id: item.id,
      name: String(name),
      category: data.label,
      description: values.description || asset.description || "",
      photoLabel: asset.photoLabel || `Photo de ${name}`,
      imageUrl: data.slug === "wheels" && typeof values.image_file === "string" && /^[a-z0-9][a-z0-9._-]*\.(?:jpg|jpeg|png|webp|gif)$/i.test(values.image_file)
        ? `Wheels/${encodeURIComponent(values.image_file)}`
        : "",
      imageDataUrl: asset.imageDataUrl || "",
      values,
      details,
      metrics
    };
  }

  async function getJson(url) {
    const response = await fetch(url, { cache: "no-store" });
    let payload;
    try {
      payload = await response.json();
    } catch (error) {
      throw new Error(`Le serveur a répondu sans données JSON valides (${response.status}).`);
    }
    if (!response.ok) {
      throw new Error(payload.error || `Erreur HTTP ${response.status}.`);
    }
    return payload;
  }

  async function loadLegacyWheelAssets() {
    const fileNames = await getJson("Wheels/index.json");
    if (!Array.isArray(fileNames) || fileNames.some((fileName) =>
      typeof fileName !== "string" || !/^[a-z0-9][a-z0-9-]*\.json$/i.test(fileName) || fileName.toLowerCase() === "index.json"
    )) {
      throw new Error("Wheels/index.json ne contient pas une liste de fiches valide.");
    }
    const models = await Promise.all(fileNames.map(async (fileName) => {
      const model = await getJson(`Wheels/${encodeURIComponent(fileName)}`);
      if (!model || typeof model.id !== "string") {
        throw new Error(`Le fichier Wheels/${fileName} ne contient pas d'identifiant.`);
      }
      return model;
    }));
    return new Map(models.map((model) => [model.id, model]));
  }

  async function selectCategory(category) {
    const loadId = ++categoryLoadId;
    activeCategory = category;
    activeCategoryData = null;
    activeProducts = [];
    renderFilters();
    renderCategoryControls({ fields: [], items: [] });
    renderSortOptions({ fields: [], items: [] });
    catalogTitle.textContent = category.label;
    productCount.textContent = "";
    catalogStatus.classList.remove("error");
    catalogStatus.textContent = `Chargement de ${category.label}…`;
    productGrid.replaceChildren();

    try {
      const data = await getJson(`/api/categories/${encodeURIComponent(category.slug)}`);
      if (loadId !== categoryLoadId) return;

      let wheelAssets = new Map();
      let assetWarning = "";
      if (category.slug === "wheels" && data.items.some((item) => !item.values.image_file)) {
        try {
          wheelAssets = await loadLegacyWheelAssets();
        } catch (error) {
          if (!data.fields.some((field) => field.key === "image_file")) {
            assetWarning = ` Les images ou descriptions de roues n'ont pas pu être chargées : ${error.message}`;
          }
        }
      }
      if (loadId !== categoryLoadId) return;

      activeCategoryData = data;
      activeProducts = data.items.map((item) => createProduct(data, item, wheelAssets));
      renderCategoryControls(data);
      renderSortOptions(data);
      updateSortControls();
      renderProducts();
      catalogStatus.textContent = `${activeProducts.length} produit${activeProducts.length === 1 ? "" : "s"} chargé${activeProducts.length === 1 ? "" : "s"}.${assetWarning}`;
      if (assetWarning) catalogStatus.classList.add("error");
    } catch (error) {
      if (loadId !== categoryLoadId) return;
      activeCategoryData = null;
      activeProducts = [];
      renderCategoryControls({ fields: [], items: [] });
      renderSortOptions({ fields: [], items: [] });
      updateSortControls();
      productCount.textContent = "0 produit";
      productGrid.replaceChildren();
      catalogStatus.textContent = `Chargement de ${category.label} impossible : ${error.message} Vérifiez que le site est lancé avec StartSite.bat.`;
      catalogStatus.classList.add("error");
    }
  }

  function renderProducts() {
    if (!activeCategoryData) return;
    const query = searchInput.value.trim().toLocaleLowerCase("fr");
    const filtered = activeProducts.filter((product) => {
      const searchable = [
        product.name,
        product.category,
        product.description,
        ...Object.values(product.values)
      ].join(" ").toLocaleLowerCase("fr");
      return searchable.includes(query) && matchesFilters(product);
    });
    const selectedKey = sortCriterion.value;
    if (selectedKey) {
      const direction = sortDirection.value === "desc" ? -1 : 1;
      filtered.sort((left, right) => {
        const leftValue = left.values[selectedKey];
        const rightValue = right.values[selectedKey];
        if (leftValue == null) return rightValue == null ? 0 : 1;
        if (rightValue == null) return -1;
        if (typeof leftValue === "number" && typeof rightValue === "number") {
          return direction * (leftValue - rightValue);
        }
        return direction * String(leftValue).localeCompare(String(rightValue), "fr", { numeric: true });
      });
    }

    catalogTitle.textContent = activeCategory.label;
    productCount.textContent = `${filtered.length} produit${filtered.length === 1 ? "" : "s"}`;
    productGrid.replaceChildren();

    if (filtered.length === 0) {
      const empty = document.createElement("p");
      empty.className = "catalog-empty";
      empty.textContent = activeProducts.length
        ? "Aucun produit ne correspond à cette recherche ou à ces filtres."
        : "Aucun produit n'est encore renseigné dans cette catégorie.";
      productGrid.append(empty);
      return;
    }

    filtered.forEach((product) => {
      const card = document.createElement("article");
      card.className = "product-card";
      if (product.metrics.length > 4) card.classList.add("dense-metrics");
      if (product.metrics.length === 0) card.classList.add("no-metrics");

      const photo = document.createElement("div");
      photo.className = "product-photo";
      if (product.imageUrl || product.imageDataUrl) {
        const image = document.createElement("img");
        image.src = product.imageUrl || product.imageDataUrl;
        image.alt = product.photoLabel;
        image.loading = "lazy";
        photo.append(image);
      } else {
        photo.setAttribute("role", "img");
        photo.setAttribute("aria-label", product.photoLabel);
        const photoLabel = document.createElement("span");
        photoLabel.textContent = product.photoLabel;
        photo.append(photoLabel);
      }

      const content = document.createElement("div");
      content.className = "product-content";
      const overview = document.createElement("div");
      overview.className = "product-overview";
      const categoryLabel = document.createElement("span");
      categoryLabel.className = "product-category";
      categoryLabel.textContent = product.category;
      const title = document.createElement("h3");
      title.textContent = product.name;
      const description = document.createElement("p");
      description.className = "product-description";
      description.textContent = product.description;
      const details = document.createElement("dl");
      details.className = "product-details";
      product.details.forEach(([label, value]) => {
        const row = document.createElement("div");
        const term = document.createElement("dt");
        term.textContent = `${label}:`;
        const detail = document.createElement("dd");
        detail.textContent = value;
        row.append(term, detail);
        details.append(row);
      });
      overview.append(categoryLabel, title, description, details);

      const metricsPanel = document.createElement("div");
      metricsPanel.className = "product-metrics";
      const metricsTitle = document.createElement("strong");
      metricsTitle.className = "product-metrics-title";
      metricsTitle.textContent = "Caractéristiques";
      metricsPanel.append(metricsTitle);
      product.metrics.forEach(([field, value]) => {
        const row = document.createElement("div");
        row.className = "product-metric";
        if (["downhill", "freeride", "vitesse_de_pointe", "top_speed"].includes(field.key)) {
          row.classList.add("product-metric-performance");
        }
        const metricLabel = document.createElement("span");
        metricLabel.textContent = `${field.label}:`;
        const metricScore = document.createElement("span");
        metricScore.className = "product-metric-score";
        metricScore.textContent = Number(value).toFixed(1);
        const meter = document.createElement("div");
        meter.className = "product-meter";
        meter.setAttribute("role", "meter");
        meter.setAttribute("aria-label", field.label);
        meter.setAttribute("aria-valuemin", "0");
        meter.setAttribute("aria-valuemax", "10");
        meter.setAttribute("aria-valuenow", String(value));
        meter.setAttribute("aria-valuetext", `${Number(value).toFixed(1)} sur 10`);
        meter.style.setProperty("--meter-fill", `${value * 10}%`);
        row.append(metricLabel, metricScore, meter);
        metricsPanel.append(row);
      });

      content.append(overview, metricsPanel);
      card.append(photo, content);
      productGrid.append(card);
    });
  }

  function updateSortControls() {
    const hasSortOptions = sortCriterion.options.length > 1;
    sortCriterion.disabled = !hasSortOptions;
    sortDirection.disabled = !hasSortOptions || !sortCriterion.value;
  }

  function setMenuVisibility(visible) {
    document.getElementById("top-menu").hidden = !visible;
    document.getElementById("show-menu").hidden = visible;
    document.getElementById("hide-menu").setAttribute("aria-expanded", String(visible));
    document.getElementById("show-menu").setAttribute("aria-expanded", String(!visible));
  }

  categories.forEach((category) => {
    category.button.addEventListener("click", () => selectCategory(category));
  });
  document.getElementById("hide-menu").addEventListener("click", () => setMenuVisibility(false));
  document.getElementById("show-menu").addEventListener("click", () => setMenuVisibility(true));
  resetCategoryFilters.addEventListener("click", resetCategoryFilterValues);
  searchInput.addEventListener("input", renderProducts);
  sortCriterion.addEventListener("change", () => {
    updateSortControls();
    renderProducts();
  });
  sortDirection.addEventListener("change", renderProducts);
  renderFilters();
  const initialCategory = categories.find((category) => category.slug === "wheels") || categories[0];
  if (initialCategory) {
    selectCategory(initialCategory);
  } else {
    catalogStatus.textContent = "Aucune catégorie n'est configurée dans Setup.html.";
    catalogStatus.classList.add("error");
  }
})();
