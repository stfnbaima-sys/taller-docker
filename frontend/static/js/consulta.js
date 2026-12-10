const consultationEndpoint = "/api/reparaciones/consulta";
const quoteEndpoint = "/api/presupuestos/consulta";
const decisionEndpoint = "/api/presupuestos/decision";
const form = document.querySelector("#customer-lookup");
const dniInput = document.querySelector("#lookup-dni");
const accessCodeInput = document.querySelector("#lookup-code");
const lookupButton = document.querySelector("#lookup-button");
const lookupStatus = document.querySelector("#lookup-status");
const resultsPanel = document.querySelector("#results-panel");
const resultsList = document.querySelector("#results-list");
const currencyFormatter = new Intl.NumberFormat("es-ES", {
  style: "currency",
  currency: "EUR",
});

function getErrorMessage(error) {
  console.error(error);
  if (error instanceof TypeError) {
    return "No se pudo conectar con el servicio de consulta. Inténtalo más tarde.";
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

async function requestJson(url, options) {
  const response = await fetch(url, {
    ...options,
    cache: "no-store",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (response.status === 429) {
    throw new Error("Has alcanzado el límite de consultas. Espera un minuto e inténtalo de nuevo.");
  }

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

function appendText(parent, tagName, text, className = "") {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  element.textContent = text;
  parent.append(element);
  return element;
}

function formatDateTime(value) {
  return new Intl.DateTimeFormat("es-ES", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function renderQuote(container, quote, dni, code) {
  container.replaceChildren();
  const panel = document.createElement("section");
  panel.className = "quote-card";
  appendText(panel, "h4", `Presupuesto #${quote.version}`);
  appendText(panel, "p", `Estado: ${quote.estado}`);

  const items = document.createElement("ul");
  items.className = "quote-items";
  for (const line of quote.lineas) {
    const item = document.createElement("li");
    const description = document.createElement("span");
    description.textContent = line.descripcion;
    const cost = document.createElement("strong");
    cost.textContent = currencyFormatter.format(Number(line.coste));
    item.append(description, cost);
    items.append(item);
  }
  panel.append(items);

  const totals = document.createElement("dl");
  totals.className = "quote-totals";
  for (const [label, value, emphasized] of [
    ["Subtotal", quote.subtotal, false],
    ["IVA (21%)", quote.iva, false],
    ["Total", quote.total, true],
  ]) {
    const row = document.createElement("div");
    const term = document.createElement("dt");
    term.textContent = label;
    const amount = document.createElement("dd");
    amount.textContent = currencyFormatter.format(Number(value));
    if (emphasized) {
      row.className = "quote-total";
    }
    row.append(term, amount);
    totals.append(row);
  }
  panel.append(totals);
  appendText(panel, "p", `Enviado: ${formatDateTime(quote.fecha_envio)}`);

  if (quote.estado !== "enviado") {
    if (quote.fecha_decision) {
      appendText(panel, "p", `Respondido: ${formatDateTime(quote.fecha_decision)}`);
    }
    container.append(panel);
    return;
  }

  appendText(
    panel,
    "p",
    "Dibuja tu firma en el recuadro. Se guardará junto con la decisión y la fecha y hora; esta firma dibujada no usa un certificado digital cualificado.",
    "muted-copy",
  );
  const canvas = document.createElement("canvas");
  canvas.className = "signature-canvas";
  canvas.width = 520;
  canvas.height = 180;
  canvas.setAttribute("aria-label", "Recuadro para dibujar la firma digital");
  panel.append(canvas);

  const context = canvas.getContext("2d");
  context.lineWidth = 2.5;
  context.lineCap = "round";
  context.lineJoin = "round";
  context.strokeStyle = "#1d2939";
  let drawing = false;
  let hasSignature = false;

  function canvasPoint(event) {
    const bounds = canvas.getBoundingClientRect();
    return {
      x: (event.clientX - bounds.left) * (canvas.width / bounds.width),
      y: (event.clientY - bounds.top) * (canvas.height / bounds.height),
    };
  }

  canvas.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    drawing = true;
    canvas.setPointerCapture(event.pointerId);
    const point = canvasPoint(event);
    context.beginPath();
    context.moveTo(point.x, point.y);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!drawing) {
      return;
    }
    const point = canvasPoint(event);
    context.lineTo(point.x, point.y);
    context.stroke();
    hasSignature = true;
  });
  canvas.addEventListener("pointerup", () => {
    drawing = false;
  });
  canvas.addEventListener("pointercancel", () => {
    drawing = false;
  });

  const controls = document.createElement("div");
  controls.className = "signature-controls";
  let submittingDecision = false;
  const clearButton = document.createElement("button");
  clearButton.className = "secondary-button";
  clearButton.type = "button";
  clearButton.textContent = "Borrar firma";
  clearButton.addEventListener("click", () => {
    context.clearRect(0, 0, canvas.width, canvas.height);
    hasSignature = false;
  });
  controls.append(clearButton);

  for (const [decision, label] of [
    ["aceptado", "Aceptar presupuesto"],
    ["rechazado", "Rechazar presupuesto"],
  ]) {
    const button = document.createElement("button");
    button.className = decision === "aceptado" ? "primary-button" : "secondary-button";
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", async () => {
      if (submittingDecision) {
        return;
      }
      if (!hasSignature) {
        appendText(panel, "p", "Dibuja tu firma antes de responder.", "inline-error");
        return;
      }
      const action = decision === "aceptado" ? "aceptar" : "rechazar";
      if (!window.confirm(`¿Confirmas que quieres ${action} este presupuesto?`)) {
        return;
      }

      submittingDecision = true;
      controls.querySelectorAll("button").forEach((control) => {
        control.disabled = true;
      });
      try {
        const updated = await requestJson(decisionEndpoint, {
          method: "POST",
          body: JSON.stringify({
            dni,
            codigo: code,
            decision,
            firma_png: canvas.toDataURL("image/png"),
          }),
        });
        renderQuote(container, updated, dni, code);
      } catch (error) {
        appendText(panel, "p", getErrorMessage(error), "inline-error");
        submittingDecision = false;
        controls.querySelectorAll("button").forEach((control) => {
          control.disabled = false;
        });
      }
    });
    controls.append(button);
  }
  panel.append(controls);
  container.append(panel);
}

function renderQuoteAccess(repair, dni) {
  const section = document.createElement("section");
  section.className = "quote-access";
  appendText(section, "h3", "Presupuesto");
  if (!repair.presupuesto_disponible) {
    appendText(section, "p", "El taller todavía no ha enviado un presupuesto.");
    return section;
  }

  const stateLabel = repair.presupuesto_estado
    ? `Último presupuesto: ${repair.presupuesto_estado}`
    : "Hay un presupuesto disponible.";
  appendText(section, "p", stateLabel);

  const form = document.createElement("form");
  form.className = "quote-access-form";
  const label = document.createElement("label");
  label.className = "field";
  const labelText = document.createElement("span");
  labelText.textContent = "Código facilitado por el taller";
  const input = document.createElement("input");
  input.type = "text";
  input.name = "codigo";
  input.minLength = 32;
  input.maxLength = 32;
  input.autocomplete = "off";
  input.autocapitalize = "off";
  input.spellcheck = false;
  input.required = true;
  label.append(labelText, input);

  const submit = document.createElement("button");
  submit.className = "secondary-button";
  submit.type = "submit";
  submit.textContent = "Ver presupuesto";
  const statusMessage = document.createElement("p");
  statusMessage.className = "status-message";
  statusMessage.setAttribute("role", "status");
  const quoteContent = document.createElement("div");
  form.append(label, submit, statusMessage);
  section.append(form, quoteContent);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    submit.disabled = true;
    statusMessage.dataset.type = "";
    statusMessage.textContent = "Consultando presupuesto…";
    quoteContent.replaceChildren();
    try {
      const code = input.value.trim();
      const quote = await requestJson(quoteEndpoint, {
        method: "POST",
        body: JSON.stringify({ dni, codigo: code }),
      });
      statusMessage.textContent = "";
      renderQuote(quoteContent, quote, dni, code);
    } catch (error) {
      statusMessage.dataset.type = "error";
      statusMessage.textContent = getErrorMessage(error);
    } finally {
      submit.disabled = false;
    }
  });
  return section;
}

function renderRepairs(repairs, dni) {
  resultsList.replaceChildren();

  for (const repair of repairs) {
    const card = document.createElement("article");
    card.className = "customer-repair";
    appendText(card, "h3", `${repair.matricula} — ${repair.marca} ${repair.modelo} (${repair.anio})`);

    const summary = document.createElement("dl");
    summary.className = "repair-summary";
    for (const [label, value] of [
      ["Entrada", repair.fecha_entrada],
      ["Salida", repair.fecha_salida || "—"],
      ["Estado actual", repair.estado],
    ]) {
      const row = document.createElement("div");
      appendText(row, "dt", label);
      appendText(row, "dd", value);
      summary.append(row);
    }
    card.append(summary);

    appendText(card, "h4", "Historial de estado");
    const timeline = document.createElement("ol");
    timeline.className = "status-timeline";
    if (repair.historial.length === 0) {
      appendText(timeline, "li", "Todavía no hay actualizaciones compartidas.");
    } else {
      for (const event of repair.historial) {
        const entry = document.createElement("li");
        appendText(entry, "strong", event.estado);
        appendText(entry, "time", formatDateTime(event.fecha));
        if (event.observacion) {
          appendText(entry, "p", event.observacion);
        }
        timeline.append(entry);
      }
    }
    card.append(timeline, renderQuoteAccess(repair, dni));
    resultsList.append(card);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  lookupButton.disabled = true;
  lookupButton.textContent = "Consultando…";
  lookupStatus.dataset.type = "";
  lookupStatus.textContent = "Consultando reparaciones…";
  resultsPanel.hidden = true;
  resultsList.replaceChildren();

  try {
    const dni = dniInput.value.trim().toUpperCase();
    const codigoAcceso = accessCodeInput.value.trim();
    const repairs = await requestJson(consultationEndpoint, {
      method: "POST",
      body: JSON.stringify({ dni, codigo_acceso: codigoAcceso }),
    });

    if (!Array.isArray(repairs)) {
      throw new Error("La API devolvió un formato de listado inesperado.");
    }

    if (repairs.length === 0) {
      lookupStatus.textContent = "No encontramos una reparación asociada a esos datos. Comprueba el DNI/NIE y el código facilitado por el taller.";
      return;
    }

    renderRepairs(repairs, dni);
    resultsPanel.hidden = false;
    lookupStatus.dataset.type = "success";
    lookupStatus.textContent = `${repairs.length} ${
      repairs.length === 1 ? "reparación encontrada" : "reparaciones encontradas"
    }.`;
  } catch (error) {
    lookupStatus.dataset.type = "error";
    lookupStatus.textContent = `No se pudo completar la consulta: ${getErrorMessage(error)}`;
  } finally {
    lookupButton.disabled = false;
    lookupButton.textContent = "Consultar mi reparación";
  }
});
