const form = document.querySelector("#login-form");
const statusMessage = document.querySelector("#login-status");
const loginButton = document.querySelector("#login-button");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginButton.disabled = true;
  loginButton.textContent = "Comprobando…";
  statusMessage.textContent = "";
  statusMessage.dataset.type = "";

  const values = new FormData(form);
  try {
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        username: values.get("username").trim(),
        password: values.get("password"),
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "No se pudo iniciar sesión.");
    }

    window.location.replace("/");
  } catch (error) {
    statusMessage.dataset.type = "error";
    statusMessage.textContent = error.message || "No se pudo conectar con el servicio.";
  } finally {
    loginButton.disabled = false;
    loginButton.textContent = "Entrar";
  }
});
