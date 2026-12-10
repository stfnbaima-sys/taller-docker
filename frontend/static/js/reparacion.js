const params = new URLSearchParams(window.location.search);
const repairId = Number(params.get("id"));
const repairHeading = document.querySelector("#repair-heading");
const statusForm = document.querySelector("#status-form");
const statusSelect = document.querySelector("#repair-state");
const statusNote = document.querySelector("#status-note");
const shareNote = document.querySelector("#share-note");
const statusMessage = document.querySelector("#status-message");
const statusButton = document.querySelector("#status-button");
const historyList = document.querySelector("#history-list");
const budgetForm = document.querySelector("#budget-form");
const budgetLines = document.querySelector("#budget-lines");
const addLineButton = document.querySelector("#add-line-button");
const budgetMessage = document.querySelector("#budget-message");
const budgetButton = document.querySelector("#budget-button");
const budgetHistory = document.querySelector("#budget-history");
const codePanel = document.querySelector("#access-code-panel");
const codeText = document.querySelector("#access-code");
const copyCodeButton = document.querySelector("#copy-code-button");
const copyCodeStatus = document.querySelector("#copy-code-status");
const customerCodeButton = document.querySelector("#generate-customer-code");
const customerCodePanel = document.querySelector("#customer-code-panel");
const customerCodeText = document.querySelector("#customer-access-code");
const copyCustomerCodeButton = document.querySelector("#copy-customer-code");
const customerCodeStatus = document.querySelector("#customer-code-status");
const invoiceForm = document.querySelector("#invoice-form");
const invoiceClientName = document.querySelector("#invoice-client-name");
const invoiceDni = document.querySelector("#invoice-dni");
const invoiceAddress = document.querySelector("#invoice-address");
const invoiceLines = document.querySelector("#invoice-lines");
const addInvoiceLineButton = document.querySelector("#invoice-add-line");
const invoiceMessage = document.querySelector("#invoice-message");
const invoiceButton = document.querySelector("#invoice-submit");
const invoiceHistory = document.querySelector("#invoice-history");
const currencyFormatter = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
});
let hasPendingBudget = false;

function apiErrorMessage(detail) {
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
    cache: "no-store",
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error("El servidor devolvió un formato inesperado.");
  }
  const data = await response.json();
  if (!response.ok) {
    throw new Error(apiErrorMessage(data.detail));
  }
  return data;
}

function formatDateTime(value) {
  return new Intl.DateTimeFormat("es-ES", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function appendText(parent, tagName, text, className = "") {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  element.textContent = text;
  parent.append(element);
  return element;
}

function setMessage(element, message, type = "") {
  element.textContent = message;
  element.dataset.type = type;
}

function showAccessCode(code) {
  codeText.textContent = code;
  copyCodeStatus.textContent = "";
  codePanel.hidden = false;
  codePanel.scrollIntoView({ behavior: "smooth", block: "center" });
}

function renderHistory(history) {
  historyList.replaceChildren();
  if (history.length === 0) {
    appendText(historyList, "li", "Todavía no hay cambios registrados.");
    return;
  }

  for (const event of history) {
    const item = document.createElement("li");
    const header = document.createElement("div");
    header.className = "timeline-heading";
    appendText(header, "strong", event.estado);
    appendText(header, "time", formatDateTime(event.fecha));
    item.append(header);
    appendText(
      item,
      "span",
      event.visible_cliente ? "Visible para el cliente" : "Solo personal",
      "visibility-label",
    );
    if (event.observacion) {
      appendText(item, "p", event.observacion);
    }
    if (event.empleado_usuario) {
      appendText(item, "small", `Registrado por ${event.empleado_usuario}`);
    }
    historyList.append(item);
  }
}

function renderBudgets(budgets) {
  budgetHistory.replaceChildren();
  hasPendingBudget = budgets.some((budget) => budget.estado === "enviado");
  budgetForm.querySelectorAll("input, button").forEach((control) => {
    control.disabled = hasPendingBudget;
  });
  if (hasPendingBudget) {
    setMessage(
      budgetMessage,
      "Hay un presupuesto pendiente. Regenera su código si es necesario o espera la respuesta antes de crear otro.",
    );
  } else {
    setMessage(budgetMessage, "");
  }

  if (budgets.length === 0) {
    appendText(budgetHistory, "p", "Todavía no se han creado presupuestos.");
    return;
  }

  for (const budget of budgets) {
    const card = document.createElement("article");
    card.className = "budget-record";
    appendText(card, "h4", `Presupuesto ${budget.version} — ${budget.estado}`);
    appendText(card, "p", `Enviado: ${formatDateTime(budget.fecha_envio)}`);
    if (budget.fecha_decision) {
      appendText(card, "p", `Respondido: ${formatDateTime(budget.fecha_decision)}`);
    }

    const lines = document.createElement("ul");
    lines.className = "quote-items";
    for (const line of budget.lineas) {
      const item = document.createElement("li");
      appendText(item, "span", line.descripcion);
      appendText(item, "strong", currencyFormatter.format(Number(line.coste)));
      lines.append(item);
    }
    card.append(lines);

    const totals = document.createElement("p");
    totals.className = "budget-record-totals";
    totals.textContent = `Subtotal ${currencyFormatter.format(Number(budget.subtotal))} · IVA ${currencyFormatter.format(Number(budget.iva))} · Total ${currencyFormatter.format(Number(budget.total))}`;
    card.append(totals);

    if (budget.estado === "enviado") {
      const rotateButton = document.createElement("button");
      rotateButton.className = "secondary-button";
      rotateButton.type = "button";
      rotateButton.textContent = "Generar nuevo código";
      rotateButton.addEventListener("click", async () => {
        rotateButton.disabled = true;
        try {
          const result = await requestJson(`/api/presupuestos/${budget.id}/codigo`, {
            method: "POST",
          });
          showAccessCode(result.codigo_acceso);
        } catch (error) {
          setMessage(budgetMessage, error.message, "error");
        } finally {
          rotateButton.disabled = false;
        }
      });
      card.append(rotateButton);
    }

    if (budget.firma_disponible) {
      const signature = document.createElement("img");
      signature.className = "stored-signature";
      signature.src = `/api/presupuestos/${budget.id}/firma`;
      signature.alt = "Firma registrada por el cliente";
      card.append(signature);
    }
    budgetHistory.append(card);
  }
}

function renderInvoices(invoices) {
  invoiceHistory.replaceChildren();
  if (invoices.length === 0) {
    appendText(invoiceHistory, "p", "Todavía no se han creado facturas.");
    return;
  }

  for (const invoice of invoices) {
    const card = document.createElement("article");
    card.className = "invoice-card";
    appendText(card, "h3", `Factura ${invoice.numero}`);
    appendText(card, "p", `Fecha: ${formatDateTime(invoice.fecha_emision)}`);
    appendText(
      card,
      "p",
      `${invoice.emisor_nombre}${invoice.emisor_nif ? ` · NIF ${invoice.emisor_nif}` : ""}`,
    );
    if (invoice.emisor_direccion) {
      appendText(card, "p", invoice.emisor_direccion);
    } else {
      appendText(
        card,
        "p",
        "Falta configurar la dirección fiscal del emisor.",
        "inline-error",
      );
    }
    appendText(card, "p", `${invoice.cliente} · ${invoice.dni}`);
    appendText(card, "p", invoice.direccion_facturacion);

    const lines = document.createElement("ul");
    lines.className = "quote-items";
    for (const line of invoice.lineas) {
      const item = document.createElement("li");
      const description = document.createElement("span");
      const unit = line.tipo === "mano_obra" ? "h" : "ud.";
      description.textContent =
        `${line.descripcion} (${line.cantidad} ${unit} × ` +
        `${currencyFormatter.format(Number(line.precio_unitario))})`;
      const amount = document.createElement("strong");
      amount.textContent = currencyFormatter.format(Number(line.total));
      item.append(description, amount);
      lines.append(item);
    }
    card.append(lines);

    const totals = document.createElement("dl");
    totals.className = "quote-totals";
    for (const [label, value, emphasized] of [
      ["Subtotal", invoice.subtotal, false],
      ["IVA", invoice.iva, false],
      ["Total", invoice.total, true],
    ]) {
      const row = document.createElement("div");
      appendText(row, "dt", label);
      appendText(row, "dd", currencyFormatter.format(Number(value)));
      if (emphasized) {
        row.className = "quote-total";
      }
      totals.append(row);
    }
    card.append(totals);

    const printButton = document.createElement("button");
    printButton.className = "secondary-button invoice-print-button";
    printButton.type = "button";
    printButton.textContent = "Imprimir factura";
    printButton.addEventListener("click", () => {
      document.querySelectorAll(".invoice-card").forEach((item) => {
        item.classList.remove("print-target");
      });
      card.classList.add("print-target");
      document.body.classList.add("printing-invoice");
      window.print();
      window.addEventListener(
        "afterprint",
        () => {
          card.classList.remove("print-target");
          document.body.classList.remove("printing-invoice");
        },
        { once: true },
      );
    });
    card.append(printButton);
    invoiceHistory.append(card);
  }
}

async function loadInvoices() {
  invoiceHistory.replaceChildren();
  try {
    const invoices = await requestJson(`/api/reparaciones/${repairId}/facturas`);
    renderInvoices(invoices);
  } catch (error) {
    appendText(invoiceHistory, "p", `No se pudieron cargar las facturas: ${error.message}`, "inline-error");
  }
}

async function loadRepair() {
  if (!Number.isSafeInteger(repairId) || repairId < 1) {
    repairHeading.textContent = "Falta un identificador de reparación válido.";
    statusForm.hidden = true;
    budgetForm.hidden = true;
    invoiceForm.hidden = true;
    return;
  }

  try {
    const repair = await requestJson(`/api/reparaciones/${repairId}/seguimiento`);
    repairHeading.textContent = `#${repair.id} · ${repair.matricula} · ${repair.marca} ${repair.modelo} (${repair.anio}) · ${repair.estado}`;
    if ([...statusSelect.options].some((option) => option.value === repair.estado)) {
      statusSelect.value = repair.estado;
    }
    invoiceClientName.value = repair.cliente || "";
    invoiceDni.value = repair.dni || "";
    renderHistory(repair.historial);
    renderBudgets(repair.presupuestos);
    await loadInvoices();
  } catch (error) {
    repairHeading.textContent = `No se pudo cargar la reparación: ${error.message}`;
    statusForm.hidden = true;
    budgetForm.hidden = true;
    invoiceForm.hidden = true;
  }
}

function addBudgetLine() {
  if (budgetLines.children.length >= 50) {
    setMessage(budgetMessage, "El presupuesto admite un máximo de 50 trabajos.", "error");
    return;
  }

  const row = document.createElement("div");
  row.className = "budget-line";

  const descriptionLabel = document.createElement("label");
  descriptionLabel.className = "field";
  const descriptionText = document.createElement("span");
  descriptionText.textContent = "Trabajo o repuesto";
  const description = document.createElement("input");
  description.name = "descripcion";
  description.type = "text";
  description.maxLength = 200;
  description.required = true;
  descriptionLabel.append(descriptionText, description);

  const costLabel = document.createElement("label");
  costLabel.className = "field";
  const costText = document.createElement("span");
  costText.textContent = "Coste antes de IVA (€)";
  const cost = document.createElement("input");
  cost.name = "coste";
  cost.type = "number";
  cost.min = "0.01";
  cost.max = "99999999.99";
  cost.step = "0.01";
  cost.inputMode = "decimal";
  cost.required = true;
  cost.addEventListener("input", updateBudgetPreview);
  costLabel.append(costText, cost);

  const remove = document.createElement("button");
  remove.className = "remove-line-button";
  remove.type = "button";
  remove.textContent = "Quitar";
  remove.addEventListener("click", () => {
    row.remove();
    updateBudgetPreview();
  });
  row.append(descriptionLabel, costLabel, remove);
  budgetLines.append(row);
  updateBudgetPreview();
}

function updateBudgetPreview() {
  const subtotalCents = [...budgetLines.querySelectorAll('input[name="coste"]')]
    .reduce((sum, input) => {
      const value = Number(input.value);
      return Number.isFinite(value) && value > 0 ? sum + Math.round(value * 100) : sum;
    }, 0);
  const ivaCents = Math.round(subtotalCents * 0.21);
  document.querySelector("#preview-subtotal").textContent =
    currencyFormatter.format(subtotalCents / 100);
  document.querySelector("#preview-iva").textContent = currencyFormatter.format(ivaCents / 100);
  document.querySelector("#preview-total").textContent =
    currencyFormatter.format((subtotalCents + ivaCents) / 100);
}

function addInvoiceLine() {
  if (invoiceLines.children.length >= 50) {
    setMessage(invoiceMessage, "La factura admite un máximo de 50 líneas.", "error");
    return;
  }

  const row = document.createElement("div");
  row.className = "invoice-line";

  function addField(labelText, control) {
    const label = document.createElement("label");
    label.className = "field";
    appendText(label, "span", labelText);
    label.append(control);
    row.append(label);
  }

  const type = document.createElement("select");
  type.name = "tipo";
  type.required = true;
  for (const [value, label] of [
    ["mano_obra", "Mano de obra"],
    ["material", "Material o repuesto"],
  ]) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    type.append(option);
  }
  addField("Tipo", type);

  const description = document.createElement("input");
  description.name = "descripcion";
  description.type = "text";
  description.maxLength = 200;
  description.required = true;
  addField("Descripción", description);

  const quantity = document.createElement("input");
  quantity.name = "cantidad";
  quantity.type = "number";
  quantity.min = "0.01";
  quantity.max = "999999.99";
  quantity.step = "0.25";
  quantity.value = "1";
  quantity.inputMode = "decimal";
  quantity.required = true;
  quantity.addEventListener("input", updateInvoicePreview);
  addField("Horas / unidades", quantity);

  const price = document.createElement("input");
  price.name = "precio_unitario";
  price.type = "number";
  price.min = "0.01";
  price.max = "99999999.99";
  price.step = "0.01";
  price.inputMode = "decimal";
  price.required = true;
  price.addEventListener("input", updateInvoicePreview);
  addField("Tarifa / precio unitario (€)", price);

  const tax = document.createElement("input");
  tax.name = "iva_porcentaje";
  tax.type = "number";
  tax.min = "0";
  tax.max = "100";
  tax.step = "0.01";
  tax.value = "21";
  tax.inputMode = "decimal";
  tax.required = true;
  tax.addEventListener("input", updateInvoicePreview);
  addField("IVA (%)", tax);

  const remove = document.createElement("button");
  remove.className = "remove-line-button";
  remove.type = "button";
  remove.textContent = "Quitar";
  remove.addEventListener("click", () => {
    row.remove();
    updateInvoicePreview();
  });
  row.append(remove);
  invoiceLines.append(row);
  updateInvoicePreview();
}

function updateInvoicePreview() {
  let subtotalCents = 0;
  let ivaCents = 0;
  for (const row of invoiceLines.querySelectorAll(".invoice-line")) {
    const quantity = Number(row.querySelector('[name="cantidad"]').value);
    const price = Number(row.querySelector('[name="precio_unitario"]').value);
    const rate = Number(row.querySelector('[name="iva_porcentaje"]').value);
    if (
      Number.isFinite(quantity) &&
      Number.isFinite(price) &&
      Number.isFinite(rate) &&
      quantity > 0 &&
      price > 0 &&
      rate >= 0
    ) {
      const lineSubtotal = Math.round(quantity * price * 100);
      subtotalCents += lineSubtotal;
      ivaCents += Math.round((lineSubtotal * rate) / 100);
    }
  }
  document.querySelector("#invoice-preview-subtotal").textContent =
    currencyFormatter.format(subtotalCents / 100);
  document.querySelector("#invoice-preview-iva").textContent =
    currencyFormatter.format(ivaCents / 100);
  document.querySelector("#invoice-preview-total").textContent =
    currencyFormatter.format((subtotalCents + ivaCents) / 100);
}

statusForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusButton.disabled = true;
  setMessage(statusMessage, "Guardando estado…");
  try {
    await requestJson(`/api/reparaciones/${repairId}/estado`, {
      method: "PATCH",
      body: JSON.stringify({
        estado: statusSelect.value,
        observacion: statusNote.value.trim() || null,
        compartir_con_cliente: shareNote.checked,
      }),
    });
    statusNote.value = "";
    shareNote.checked = false;
    setMessage(statusMessage, "Estado actualizado.", "success");
    await loadRepair();
  } catch (error) {
    setMessage(statusMessage, error.message, "error");
  } finally {
    statusButton.disabled = false;
  }
});

budgetForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  budgetButton.disabled = true;
  setMessage(budgetMessage, "Creando presupuesto…");
  const lines = [...budgetLines.querySelectorAll(".budget-line")].map((row) => ({
    descripcion: row.querySelector('input[name="descripcion"]').value.trim(),
    coste: row.querySelector('input[name="coste"]').value,
  }));

  try {
    const created = await requestJson(`/api/reparaciones/${repairId}/presupuestos`, {
      method: "POST",
      body: JSON.stringify({ lineas: lines }),
    });
    showAccessCode(created.codigo_acceso);
    setMessage(budgetMessage, "Presupuesto enviado y guardado.", "success");
    budgetLines.replaceChildren();
    addBudgetLine();
    await loadRepair();
  } catch (error) {
    setMessage(budgetMessage, error.message, "error");
  } finally {
    budgetButton.disabled = hasPendingBudget;
  }
});

invoiceForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!window.confirm("La factura se emitirá y quedará guardada. ¿Quieres continuar?")) {
    return;
  }

  invoiceButton.disabled = true;
  setMessage(invoiceMessage, "Creando factura…");
  const lineas = [...invoiceLines.querySelectorAll(".invoice-line")].map((row) => ({
    tipo: row.querySelector('[name="tipo"]').value,
    descripcion: row.querySelector('[name="descripcion"]').value.trim(),
    cantidad: row.querySelector('[name="cantidad"]').value,
    precio_unitario: row.querySelector('[name="precio_unitario"]').value,
    iva_porcentaje: row.querySelector('[name="iva_porcentaje"]').value,
  }));

  try {
    const creada = await requestJson(`/api/reparaciones/${repairId}/facturas`, {
      method: "POST",
      body: JSON.stringify({
        cliente: invoiceClientName.value.trim(),
        dni: invoiceDni.value.trim().toUpperCase(),
        direccion_facturacion: invoiceAddress.value.trim(),
        lineas,
      }),
    });
    setMessage(invoiceMessage, `Factura ${creada.numero} creada.`, "success");
    invoiceLines.replaceChildren();
    invoiceAddress.value = "";
    addInvoiceLine();
    await loadInvoices();
  } catch (error) {
    setMessage(invoiceMessage, error.message, "error");
  } finally {
    invoiceButton.disabled = false;
  }
});

addLineButton.addEventListener("click", addBudgetLine);
addInvoiceLineButton.addEventListener("click", addInvoiceLine);
customerCodeButton.addEventListener("click", async () => {
  customerCodeButton.disabled = true;
  setMessage(customerCodeStatus, "Generando código…");
  try {
    const result = await requestJson(
      `/api/reparaciones/${repairId}/codigo-cliente`,
      { method: "POST" },
    );
    customerCodeText.textContent = result.codigo_acceso_cliente;
    customerCodePanel.hidden = false;
    setMessage(customerCodeStatus, "Código nuevo generado; el código anterior ya no es válido.", "success");
  } catch (error) {
    setMessage(customerCodeStatus, error.message, "error");
  } finally {
    customerCodeButton.disabled = false;
  }
});
copyCustomerCodeButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(customerCodeText.textContent);
    setMessage(customerCodeStatus, "Código copiado.", "success");
  } catch (error) {
    console.error(error);
    setMessage(customerCodeStatus, "No se pudo copiar. Selecciónalo y cópialo manualmente.", "error");
  }
});
copyCodeButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(codeText.textContent);
    setMessage(copyCodeStatus, "Código copiado.", "success");
  } catch (error) {
    setMessage(
      copyCodeStatus,
      "No se pudo copiar automáticamente. Selecciona y copia el código manualmente.",
      "error",
    );
  }
});

addBudgetLine();
addInvoiceLine();
loadRepair();
