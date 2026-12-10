const form = document.querySelector("#registro-form");
const statusMessage = document.querySelector("#registro-status");
const submitButton = document.querySelector("#registro-button");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  submitButton.disabled = true;
  submitButton.textContent = "Creando…";
  statusMessage.textContent = "";
  statusMessage.dataset.type = "";

  const values = new FormData(form);
  try {
    const response = await fetch("/api/auth/register", {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        nombre: values.get("nombre").trim(),
        usuario: values.get("usuario").trim(),
        password: values.get("password"),
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "No se pudo crear la cuenta.");
    }

    form.reset();
    statusMessage.dataset.type = "success";
    statusMessage.textContent = `Cuenta creada para ${data.nombre} (${data.usuario}).`;
  } catch (error) {
    statusMessage.dataset.type = "error";
    statusMessage.textContent = error.message || "No se pudo conectar con el servicio.";
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = "Crear empleado";
  }
});
