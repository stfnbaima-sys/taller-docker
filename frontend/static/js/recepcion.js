const repairsEndpoint = "/api/reparaciones";
const receiptsEndpoint = "/api/recepciones";
const form = document.querySelector("#receipt-form");
const repairSelect = document.querySelector("#reparacion-id");
const photoInput = document.querySelector("#fotografias");
const photoZone = document.querySelector("#zona-fotografias");
const statusMessage = document.querySelector("#receipt-status");
const submitButton = document.querySelector("#submit-button");
const skipPhotosButton = document.querySelector("#skip-photos-button");
const receiptFields = [...document.querySelectorAll("[data-recepcion-field]")];
let pendingReceiptId = null;

function formatApiError(detail) {
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc.slice(1).join(".") : "";
        return field ? `${field}: ${item.msg}` : item.msg;
      })
      .join("; ");
  }
  return typeof detail === "string" ? detail : "La API devolvió un error.";
}

async function requestJson(url, options = {}) {
  const headers = {
    Accept: "application/json",
    ...options.headers,
  };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(url, { ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error("El servidor devolvió un formato inesperado.");
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(formatApiError(data.detail));
  }
  return data;
}

function showStatus(message, type = "") {
  statusMessage.textContent = message;
  statusMessage.dataset.type = type;
}

function setReceiptFieldsDisabled(disabled) {
  for (const field of receiptFields) {
    field.disabled = disabled;
  }
}

async function loadRepairs() {
  repairSelect.replaceChildren(new Option("Cargando órdenes…", ""));
  submitButton.disabled = true;

  try {
    const [repairs, receipts] = await Promise.all([
      requestJson(repairsEndpoint),
      requestJson(receiptsEndpoint),
    ]);
    const receivedRepairIds = new Set(
      receipts.map((receipt) => String(receipt.reparacion_id)),
    );
    const availableRepairs = repairs.filter(
      (repair) => !receivedRepairIds.has(String(repair.id)),
    );
    repairSelect.replaceChildren(new Option("Selecciona una orden…", ""));

    for (const repair of availableRepairs) {
      const option = new Option(
        `#${repair.id} — ${repair.matricula} — ${repair.marca} ${repair.modelo}`,
        String(repair.id),
      );
      repairSelect.add(option);
    }

    if (availableRepairs.length === 0) {
      repairSelect.replaceChildren(new Option("No hay órdenes pendientes", ""));
      showStatus(
        repairs.length === 0
          ? "Crea una reparación antes de registrar su recepción."
          : "Todas las órdenes ya tienen una recepción registrada.",
        "error",
      );
      return;
    }

    submitButton.disabled = false;
  } catch (error) {
    repairSelect.replaceChildren(new Option("No se pudieron cargar las órdenes", ""));
    showStatus(`No se pudieron cargar las órdenes: ${error.message || "error de conexión"}`, "error");
  }
}

function getReceiptData(values) {
  const optionalText = (name) => {
    const value = values.get(name).trim();
    return value || null;
  };

  return {
    reparacion_id: Number(values.get("reparacion_id")),
    kilometros: Number(values.get("kilometros")),
    estado_llegada: values.get("estado_llegada").trim(),
    motor_arranca: values.get("motor_arranca") === "true",
    motor_funciona: values.get("motor_funciona") === "true",
    bateria_marca: optionalText("bateria_marca"),
    bateria_voltaje: optionalText("bateria_voltaje"),
    nivel_combustible: optionalText("nivel_combustible"),
    testigos_encendidos: optionalText("testigos_encendidos"),
    danos_existentes: optionalText("danos_existentes"),
    observaciones: optionalText("observaciones"),
  };
}

async function uploadPhotos(receiptId) {
  const files = [...photoInput.files];
  if (files.length === 0) {
    throw new Error("Selecciona las fotografías antes de reintentar.");
  }

  const body = new FormData();
  body.append("zona", photoZone.value);
  for (const file of files) {
    body.append("archivos", file);
  }
  return requestJson(`${receiptsEndpoint}/${receiptId}/fotografias`, {
    method: "POST",
    body,
  });
}

function resetForm() {
  pendingReceiptId = null;
  form.reset();
  photoZone.value = "General";
  setReceiptFieldsDisabled(false);
  skipPhotosButton.hidden = true;
  submitButton.textContent = "Registrar recepción";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  skipPhotosButton.hidden = true;

  if (pendingReceiptId !== null) {
    submitButton.textContent = "Reintentando…";
    showStatus(`La recepción #${pendingReceiptId} ya está creada. Reintentando guardar las fotografías…`);
    try {
      const photos = await uploadPhotos(pendingReceiptId);
      showStatus(
        `Recepción #${pendingReceiptId} guardada con ${photos.length} fotografía(s).`,
        "success",
      );
      resetForm();
      await loadRepairs();
    } catch (error) {
      showStatus(
        `La recepción #${pendingReceiptId} está guardada, pero no se pudieron guardar las fotografías: ${error.message}`,
        "error",
      );
      skipPhotosButton.hidden = false;
    } finally {
      submitButton.disabled = false;
      if (pendingReceiptId !== null) {
        submitButton.textContent = "Reintentar fotografías";
      }
    }
    return;
  }

  submitButton.textContent = "Guardando…";
  showStatus("");
  const values = new FormData(form);

  try {
    const created = await requestJson(receiptsEndpoint, {
      method: "POST",
      body: JSON.stringify(getReceiptData(values)),
    });

    if (photoInput.files.length === 0) {
      showStatus(`Recepción #${created.id} registrada correctamente.`, "success");
      resetForm();
      await loadRepairs();
      return;
    }

    pendingReceiptId = created.id;
    setReceiptFieldsDisabled(true);
    submitButton.textContent = "Guardando fotografías…";
    showStatus(`Recepción #${created.id} creada. Guardando fotografías…`);
    const photos = await uploadPhotos(created.id);
    showStatus(
      `Recepción #${created.id} registrada con ${photos.length} fotografía(s).`,
      "success",
    );
    resetForm();
    await loadRepairs();
  } catch (error) {
    if (pendingReceiptId !== null) {
      showStatus(
        `La recepción #${pendingReceiptId} está guardada, pero no se pudieron guardar las fotografías: ${error.message}`,
        "error",
      );
      skipPhotosButton.hidden = false;
    } else {
      showStatus(`No se pudo registrar la recepción: ${error.message || "error de conexión"}`, "error");
    }
  } finally {
    submitButton.disabled = false;
    if (pendingReceiptId !== null) {
      submitButton.textContent = "Reintentar fotografías";
    } else {
      submitButton.textContent = "Registrar recepción";
    }
  }
});

skipPhotosButton.addEventListener("click", async () => {
  const receiptId = pendingReceiptId;
  showStatus(`Recepción #${receiptId} finalizada sin guardar fotografías.`, "success");
  resetForm();
  await loadRepairs();
});

loadRepairs();
