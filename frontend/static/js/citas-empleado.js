const appointmentsList = document.querySelector("#appointments-list");
const appointmentsStatus = document.querySelector("#appointments-status");
const refreshButton = document.querySelector("#appointments-refresh");

function setStatus(message, type = "") {
  appointmentsStatus.textContent = message;
  appointmentsStatus.dataset.type = type;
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
  const result = await response.json();
  if (!response.ok) {
    throw new Error(
      typeof result.detail === "string" ? result.detail : "No se pudo completar la operación.",
    );
  }
  return result;
}

function renderAppointments(appointments) {
  appointmentsList.replaceChildren();
  if (appointments.length === 0) {
    appendText(appointmentsList, "p", "No hay solicitudes pendientes.");
    return;
  }

  for (const appointment of appointments) {
    const card = document.createElement("article");
    card.className = "appointment-card";
    appendText(
      card,
      "h3",
      `${appointment.fecha} a las ${String(appointment.hora).slice(0, 5)} · ${appointment.matricula}`,
    );
    appendText(
      card,
      "p",
      `${appointment.marca} ${appointment.modelo} · ${appointment.nombre} · DNI/NIE ${appointment.dni} · ${appointment.telefono}`,
    );
    appendText(card, "p", appointment.motivo, "appointment-reason");

    const actions = document.createElement("div");
    actions.className = "appointment-actions";
    for (const [estado, texto, className] of [
      ["confirmada", "Confirmar", "primary-button"],
      ["rechazada", "Rechazar", "secondary-button"],
    ]) {
      const button = document.createElement("button");
      button.className = className;
      button.type = "button";
      button.textContent = texto;
      button.addEventListener("click", async () => {
        button.disabled = true;
        try {
          await requestJson(`/api/citas/${appointment.id}`, {
            method: "PATCH",
            body: JSON.stringify({ estado }),
          });
          await loadAppointments();
        } catch (error) {
          console.error(error);
          setStatus(error.message, "error");
          button.disabled = false;
        }
      });
      actions.append(button);
    }
    card.append(actions);
    appointmentsList.append(card);
  }
}

async function loadAppointments() {
  refreshButton.disabled = true;
  setStatus("Cargando solicitudes…");
  try {
    const appointments = await requestJson("/api/citas");
    renderAppointments(appointments);
    setStatus(`${appointments.length} solicitudes pendientes.`);
  } catch (error) {
    console.error(error);
    appointmentsList.replaceChildren();
    setStatus(error.message, "error");
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener("click", loadAppointments);
loadAppointments();
