const logoutButton = document.querySelector("#logout-button");

logoutButton.addEventListener("click", async () => {
  logoutButton.disabled = true;
  logoutButton.textContent = "Cerrando sesión…";

  try {
    const response = await fetch("/api/auth/logout", {
      method: "POST",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      throw new Error("El servidor no pudo cerrar la sesión.");
    }
    window.location.replace("/consulta.html");
  } catch (error) {
    console.error(error);
    logoutButton.disabled = false;
    logoutButton.textContent = "Reintentar cierre de sesión";
  }
});
