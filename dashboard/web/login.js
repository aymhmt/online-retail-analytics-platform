const loginForm = document.querySelector("#login-form");
const loginError = document.querySelector("#login-error");
const loginSubmit = document.querySelector("#login-submit");

loginForm?.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  loginSubmit.disabled = true;
  loginSubmit.textContent = "Doğrulanıyor…";
  const form = new FormData(loginForm);
  try {
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Oturum açılamadı.");
    sessionStorage.setItem("vega_access_token", result.access_token);
    sessionStorage.setItem("vega_user_role", result.role);
    const next = new URLSearchParams(location.search).get("next") || "/";
    location.assign(next.startsWith("/") && !next.startsWith("//") ? next : "/");
  } catch (error) {
    loginError.textContent = error.message || "Oturum açılamadı.";
  } finally {
    loginSubmit.disabled = false;
    loginSubmit.textContent = "Giriş yap";
  }
});
