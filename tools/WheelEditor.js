(() => {
  const $ = (id) => document.getElementById(id);
  const form = $("wheel-form");
  const status = $("wheel-editor-status");
  const imageInput = $("wheel-image");
  const preview = $("wheel-image-preview");
  const previewPlaceholder = $("wheel-preview-placeholder");
  const colorOptions = $("wheel-color-options");
  const existingWheel = $("wheel-existing");
  const wheelId = $("wheel-id");
  const ratings = [
    ["wheel-roll-speed", "wheel-roll-speed-value"],
    ["wheel-grip", "wheel-grip-value"],
    ["wheel-braking", "wheel-braking-value"],
    ["wheel-durability", "wheel-durability-value"],
    ["wheel-freeride", "wheel-freeride-value"],
    ["wheel-top-speed", "wheel-top-speed-value"]
  ];
  const coreRatingIds = ["wheel-roll-speed", "wheel-grip", "wheel-braking", "wheel-durability"];
  const colors = [
    { value: "Noir", hex: "#171717" },
    { value: "Blanc", hex: "#f4f1f2" },
    { value: "Rouge", hex: "#e53935" },
    { value: "Orange", hex: "#f47b20" },
    { value: "Jaune", hex: "#f2d13d" },
    { value: "Vert", hex: "#42a85a" },
    { value: "Bleu", hex: "#3185d3" },
    { value: "Violet", hex: "#8655b8" },
    { value: "Rose", hex: "#e86f9a" },
    { value: "Transparent", hex: "#aeb7bd" }
  ];
  let wheelItems = [];
  let currentId = "";
  let currentImageFile = "";
  let pendingImageDataUrl = "";
  let legacyAssetWarning = "";

  const formatRating = (value) => Number(value).toFixed(1);

  function updateDownhillValue() {
    const downhill = coreRatingIds.reduce((total, id) => total + Number($(id).value), 0) / coreRatingIds.length;
    $("wheel-downhill-value").value = formatRating(downhill);
    $("wheel-downhill-value").textContent = formatRating(downhill);
  }

  colors.forEach(({ value, hex }) => {
    const label = document.createElement("label");
    label.className = "wheel-color-option";
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.name = "colors";
    checkbox.value = value;
    const swatch = document.createElement("span");
    swatch.className = "wheel-color-swatch";
    swatch.style.setProperty("--swatch-color", hex);
    const name = document.createElement("span");
    name.textContent = value;
    label.append(checkbox, swatch, name);
    colorOptions.append(label);
  });

  function showStatus(message, isError) {
    status.textContent = message;
    status.classList.toggle("error", Boolean(isError));
  }

  function setPreview(source) {
    preview.hidden = !source;
    previewPlaceholder.hidden = Boolean(source);
    if (source) preview.src = source;
    else preview.removeAttribute("src");
  }

  function readImage(file) {
    if (!file) return Promise.resolve("");
    if (!/^image\/(?:png|jpeg|webp|gif)$/i.test(file.type)) {
      return Promise.reject(new Error("Choisissez une image PNG, JPEG, WebP ou GIF."));
    }
    if (file.size > 4 * 1024 * 1024) {
      return Promise.reject(new Error("L'image dépasse la taille maximale de 4 Mo."));
    }
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(new Error("Impossible de lire cette image."));
      reader.readAsDataURL(file);
    });
  }

  function setValue(id, value) {
    $(id).value = value == null ? "" : String(value);
  }

  function setRating(id, value) {
    if (value == null || !Number.isFinite(Number(value))) return;
    $(id).value = String(value);
    const output = $(id).nextElementSibling;
    if (output) {
      output.value = formatRating(value);
      output.textContent = formatRating(value);
    }
  }

  function valuesFromForm() {
    const coreRatings = coreRatingIds.map((id) => Number($(id).value));
    const selectedColors = [...form.querySelectorAll('input[name="colors"]:checked')]
      .map((input) => input.value);
    return {
      id: currentId,
      marque: $("wheel-brand").value.trim(),
      modele: $("wheel-model").value.trim(),
      diametre_mm: Number($("wheel-diameter").value),
      largeur_mm: Number($("wheel-width").value),
      duro_a: Number($("wheel-duro").value),
      roll_speed: coreRatings[0],
      grip: coreRatings[1],
      freinage: coreRatings[2],
      durabilite: coreRatings[3],
      downhill: coreRatings.reduce((total, score) => total + score, 0) / coreRatings.length,
      freeride: Number($("wheel-freeride").value),
      vitesse_de_pointe: Number($("wheel-top-speed").value),
      offset_mm: $("wheel-offset").value === "" ? null : Number($("wheel-offset").value),
      lip_profile: $("wheel-lip-profile").value,
      color: selectedColors.join(", "),
      core_diameter_mm: $("wheel-core-diameter").value === "" ? null : Number($("wheel-core-diameter").value),
      core_width_mm: $("wheel-core-width").value === "" ? null : Number($("wheel-core-width").value),
      thane_formula: $("wheel-thane-formula").value.trim(),
      average_price: $("wheel-average-price").value === "" ? null : Number($("wheel-average-price").value),
      description: $("wheel-description").value.trim(),
      image_file: currentImageFile
    };
  }

  function updateWheelOptions(selectedId) {
    existingWheel.replaceChildren(new Option("Nouvelle roue", ""));
    [...wheelItems]
      .sort((a, b) => `${a.values.marque} ${a.values.modele}`.localeCompare(`${b.values.marque} ${b.values.modele}`, "fr"))
      .forEach((item) => {
        const label = `${item.values.marque} ${item.values.modele}`;
        existingWheel.add(new Option(label, item.id));
      });
    existingWheel.value = selectedId || "";
  }

  function resetForm() {
    form.reset();
    currentId = crypto.randomUUID ? crypto.randomUUID() : `wheel-${Date.now()}`;
    currentImageFile = "";
    pendingImageDataUrl = "";
    imageInput.value = "";
    wheelId.textContent = `ID : ${currentId}`;
    setPreview("");
    ratings.forEach(([inputId, outputId]) => {
      $(outputId).value = formatRating($(inputId).value);
      $(outputId).textContent = formatRating($(inputId).value);
    });
    updateDownhillValue();
    existingWheel.value = "";
    showStatus("Complétez la fiche, puis enregistrez-la dans le classeur.", false);
  }

  function editWheel(item) {
    const values = item.values;
    currentId = item.id;
    currentImageFile = values.image_file || "";
    pendingImageDataUrl = currentImageFile ? "" : item.legacyImageDataUrl || "";
    imageInput.value = "";
    wheelId.textContent = `ID : ${currentId}`;
    setValue("wheel-brand", values.marque);
    setValue("wheel-model", values.modele);
    setValue("wheel-diameter", values.diametre_mm);
    setValue("wheel-width", values.largeur_mm);
    setValue("wheel-duro", values.duro_a);
    setValue("wheel-offset", values.offset_mm);
    setValue("wheel-lip-profile", values.lip_profile);
    setValue("wheel-core-diameter", values.core_diameter_mm);
    setValue("wheel-core-width", values.core_width_mm);
    setValue("wheel-thane-formula", values.thane_formula);
    setValue("wheel-average-price", values.average_price);
    setValue("wheel-description", values.description || item.legacyDescription);
    const selectedColors = typeof values.color === "string"
      ? values.color.split(/[,;]+/).map((value) => value.trim()).filter(Boolean)
      : [];
    form.querySelectorAll('input[name="colors"]').forEach((input) => {
      input.checked = selectedColors.includes(input.value);
    });
    [
      ["wheel-roll-speed", values.roll_speed],
      ["wheel-grip", values.grip],
      ["wheel-braking", values.freinage],
      ["wheel-durability", values.durabilite],
      ["wheel-freeride", values.freeride],
      ["wheel-top-speed", values.vitesse_de_pointe]
    ].forEach(([id, value]) => setRating(id, value));
    updateDownhillValue();
    setPreview(currentImageFile
      ? `../Wheels/${encodeURIComponent(currentImageFile)}`
      : pendingImageDataUrl);
    existingWheel.value = item.id;
    showStatus("Modifiez les champs puis enregistrez pour mettre à jour le classeur.", false);
  }

  async function getJson(url) {
    const response = await fetch(url, { cache: "no-store" });
    let payload;
    try {
      payload = await response.json();
    } catch (error) {
      throw new Error(`Le serveur a répondu sans données JSON valides (${response.status}).`);
    }
    if (!response.ok) throw new Error(payload.error || `Erreur HTTP ${response.status}.`);
    return payload;
  }

  async function loadLegacyAssets() {
    const fileNames = await getJson("../Wheels/index.json");
    if (!Array.isArray(fileNames) || fileNames.some((fileName) =>
      typeof fileName !== "string" || !/^[a-z0-9][a-z0-9-]*\.json$/i.test(fileName) || fileName.toLowerCase() === "index.json"
    )) {
      throw new Error("Wheels/index.json ne contient pas une liste de fiches valide.");
    }
    const models = await Promise.all(fileNames.map((fileName) =>
      getJson(`../Wheels/${encodeURIComponent(fileName)}`)
    ));
    return new Map(models.filter((model) => model && typeof model.id === "string")
      .map((model) => [model.id, model]));
  }

  async function loadWheelItems() {
    const payload = await getJson("/api/categories/wheels");
    const hasImageField = payload.fields.some((field) => field.key === "image_file");
    if (!hasImageField || payload.items.some((item) => !item.values.image_file)) {
      try {
        const assets = await loadLegacyAssets();
        wheelItems = payload.items.map((item) => {
          const asset = assets.get(item.id) || {};
          return {
            ...item,
            legacyDescription: asset.description || "",
            legacyImageDataUrl: item.values.image_file ? "" : asset.imageDataUrl || ""
          };
        });
      } catch (error) {
        wheelItems = payload.items;
        if (!hasImageField) {
          legacyAssetWarning = ` Les anciennes images/description n'ont pas pu être lues : ${error.message}`;
        }
      }
    } else {
      wheelItems = payload.items;
    }
    updateWheelOptions("");
    resetForm();
    showStatus(`${wheelItems.length} roue(s) chargée(s) depuis le classeur.${legacyAssetWarning}`, Boolean(legacyAssetWarning));
  }

  async function saveWheel(event) {
    event.preventDefault();
    if (!form.reportValidity()) {
      showStatus("Complétez la marque, le modèle, le diamètre, la largeur et la dureté avant d'enregistrer.", true);
      const firstInvalid = form.querySelector(":invalid");
      if (firstInvalid) firstInvalid.focus();
      return;
    }

    try {
      const response = await fetch("/api/categories/wheels", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          id: currentId,
          values: valuesFromForm(),
          imageDataUrl: pendingImageDataUrl || null
        })
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || `Erreur HTTP ${response.status}.`);
      const existingIndex = wheelItems.findIndex((item) => item.id === payload.item.id);
      if (existingIndex < 0) wheelItems.push(payload.item);
      else wheelItems[existingIndex] = payload.item;
      currentImageFile = payload.item.values.image_file || "";
      pendingImageDataUrl = "";
      updateWheelOptions(payload.item.id);
      setPreview(currentImageFile ? `../Wheels/${encodeURIComponent(currentImageFile)}` : "");
      showStatus(`La roue « ${payload.item.values.marque} ${payload.item.values.modele} » a été enregistrée.`, false);
    } catch (error) {
      showStatus(`Enregistrement impossible : ${error.message}`, true);
    }
  }

  imageInput.addEventListener("change", async () => {
    try {
      const dataUrl = await readImage(imageInput.files[0]);
      if (dataUrl) {
        pendingImageDataUrl = dataUrl;
        setPreview(dataUrl);
      }
    } catch (error) {
      imageInput.value = "";
      showStatus(error.message, true);
    }
  });

  ratings.forEach(([inputId, outputId]) => {
    $(inputId).addEventListener("input", () => {
      $(outputId).value = formatRating($(inputId).value);
      $(outputId).textContent = formatRating($(inputId).value);
      if (coreRatingIds.includes(inputId)) updateDownhillValue();
    });
  });

  $("reset-wheel-form").addEventListener("click", resetForm);
  existingWheel.addEventListener("change", () => {
    if (!existingWheel.value) {
      resetForm();
      return;
    }
    const item = wheelItems.find((wheel) => wheel.id === existingWheel.value);
    if (item) editWheel(item);
  });
  form.addEventListener("submit", saveWheel);
  updateDownhillValue();
  loadWheelItems().catch((error) => {
    showStatus(`Impossible de charger le classeur : ${error.message} Vérifiez que le site est lancé avec StartSite.bat.`, true);
  });
})();
