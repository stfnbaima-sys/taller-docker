const form = document.querySelector("#appointment-form");
const statusMessage = document.querySelector("#appointment-status");
const submitButton = document.querySelector("#appointment-submit");
const dateInput = document.querySelector("#appointment-date");

function setStatus(message, type = "") {
  statusMessage.textContent = message;
  statusMessage.dataset.type = type;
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

function localDateString(date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

const tomorrow = new Date();
tomorrow.setDate(tomorrow.getDate() + 1);
dateInput.min = localDateString(tomorrow);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  setStatus("Enviando solicitud…");

  const values = new FormData(form);
  const solicitud = Object.fromEntries(values.entries());
  solicitud.dni = solicitud.dni.trim().toUpperCase();
  solicitud.matricula = solicitud.matricula.trim().toUpperCase();

  try {
    const response = await fetch("/api/citas/solicitar", {
      method: "POST",
      cache: "no-store",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(solicitud),
    });
    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json")) {
      throw new Error(
        response.status === 429
          ? "Se han recibido demasiadas solicitudes desde esta conexión. Espera un minuto."
          : "El servidor devolvió un formato inesperado.",
      );
    }

    const result = await response.json();
    if (!response.ok) {
      throw new Error(formatApiError(result.detail));
    }

    form.reset();
    setStatus(
      `Solicitud #${result.id} recibida. La cita todavía no está confirmada; el taller contactará contigo.`,
      "success",
    );
  } catch (error) {
    console.error(error);
    setStatus(
      error instanceof TypeError
        ? "No se pudo conectar con el taller. Inténtalo más tarde."
        : error.message,
      "error",
    );
  } finally {
    submitButton.disabled = false;
  }
});
