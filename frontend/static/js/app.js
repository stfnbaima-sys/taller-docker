const repairsEndpoint = "/api/reparaciones";
const form = document.querySelector("#repair-form");
const formStatus = document.querySelector("#form-status");
const submitButton = document.querySelector("#submit-button");
const refreshButton = document.querySelector("#refresh-button");
const listStatus = document.querySelector("#list-status");
const repairsBody = document.querySelector("#repairs-body");
const repairAccessPanel = document.querySelector("#repair-access-panel");
const repairAccessLabel = document.querySelector("#repair-access-label");
const repairAccessCode = document.querySelector("#repair-access-code");
const copyRepairAccessCodeButton = document.querySelector("#copy-repair-access-code");
const repairAccessCodeStatus = document.querySelector("#repair-access-code-status");
const currencyFormatter = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
});

function getErrorMessage(error) {
  console.error(error);
  if (error instanceof TypeError) {
    return "No se pudo conectar con la API. Comprueba que el servicio esté disponible.";
  }
  return error.message || "Se produjo un error inesperado.";
}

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
  const response = await fetch(url, {
    ...options,
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error("El servidor devolvió un formato inesperado. Comprueba la ruta /api/reparaciones.");
  }
  const data = await response.json();

  if (!response.ok) {
    throw new Error(formatApiError(data.detail));
  }
  return data;
}

function addCell(row, value) {
  const cell = document.createElement("td");
  cell.textContent = value === null || value === undefined || value === "" ? "—" : value;
  row.append(cell);
}

function renderRepairs(repairs) {
  repairsBody.replaceChildren();

  if (repairs.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.className = "empty-row";
    cell.colSpan = 8;
    cell.textContent = "Todavía no hay reparaciones registradas.";
    row.append(cell);
    repairsBody.append(row);
    return;
  }

  for (const repair of repairs) {
    const row = document.createElement("tr");
    addCell(row, repair.matricula);
    addCell(row, `${repair.marca} ${repair.modelo} (${repair.anio})`);
    addCell(row, repair.cliente);
    addCell(row, repair.averia);
    addCell(row, repair.fecha_entrada);
    addCell(row, repair.estado);
    addCell(row, repair.coste === null ? null : currencyFormatter.format(Number(repair.coste)));
    const actionCell = document.createElement("td");
    const manageLink = document.createElement("a");
    manageLink.className = "secondary-button action-link";
    manageLink.href = `/reparacion.html?id=${encodeURIComponent(repair.id)}`;
    manageLink.textContent = "Gestionar";
    actionCell.append(manageLink);
    row.append(actionCell);
    repairsBody.append(row);
  }
}

async function loadRepairs() {
  listStatus.textContent = "Cargando reparaciones…";
  listStatus.dataset.type = "";
  refreshButton.disabled = true;

  try {
    const repairs = await requestJson(repairsEndpoint);
    if (!Array.isArray(repairs)) {
      throw new Error("La API devolvió un formato de listado inesperado.");
    }
    renderRepairs(repairs);
    listStatus.textContent = `${repairs.length} reparaciones registradas`;
  } catch (error) {
    repairsBody.replaceChildren();
    listStatus.dataset.type = "error";
    listStatus.textContent = `No se pudo cargar el listado: ${getErrorMessage(error)}`;
  } finally {
    refreshButton.disabled = false;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formStatus.textContent = "";
  formStatus.dataset.type = "";
  submitButton.disabled = true;
  submitButton.textContent = "Guardando…";

  const values = new FormData(form);
  const repair = {
    matricula: values.get("matricula").trim(),
    marca: values.get("marca").trim(),
    modelo: values.get("modelo").trim(),
    anio: Number(values.get("anio")),
    cliente: values.get("cliente").trim(),
    dni: values.get("dni").trim().toUpperCase(),
    telefono: values.get("telefono").trim(),
    averia: values.get("averia").trim(),
  };

  try {
    const created = await requestJson(repairsEndpoint, {
      method: "POST",
      body: JSON.stringify(repair),
    });
    repairAccessLabel.textContent = `Reparación #${created.id} · ${created.matricula}`;
    repairAccessCode.textContent = created.codigo_acceso_cliente;
    repairAccessCodeStatus.textContent = "";
    repairAccessPanel.hidden = false;
    formStatus.dataset.type = "success";
    formStatus.textContent = `Reparación #${created.id} creada. Copia el código de acceso antes de cerrar esta página.`;
    form.reset();
    await loadRepairs();
  } catch (error) {
    formStatus.dataset.type = "error";
    formStatus.textContent = `No se pudo crear la reparación: ${getErrorMessage(error)}`;
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Crear reparación";
  }
});

copyRepairAccessCodeButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(repairAccessCode.textContent);
    repairAccessCodeStatus.dataset.type = "success";
    repairAccessCodeStatus.textContent = "Código copiado.";
  } catch (error) {
    console.error(error);
    repairAccessCodeStatus.dataset.type = "error";
    repairAccessCodeStatus.textContent = "No se pudo copiar. Selecciona y copia el código manualmente.";
  }
});

refreshButton.addEventListener("click", loadRepairs);
loadRepairs();