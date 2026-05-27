const loginForm = document.getElementById("loginForm");
const messageEl = document.getElementById("message");

if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;

    messageEl.innerText = "";

    if (username.length < 3) {
      messageEl.innerText = "Введите корректный логин.";
      return;
    }

    if (password.length < 6) {
      messageEl.innerText = "Пароль должен содержать минимум 6 символов.";
      return;
    }

    try {
      const response = await fetch("/api/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ username, password }),
      });

      const data = await response.json();

      if (!response.ok) {
        messageEl.innerText = data.detail || "Ошибка входа.";
        return;
      }

      localStorage.setItem("token", data.access_token);
      window.location.href = "/";
    } catch (error) {
      messageEl.innerText = "Ошибка сети: " + error.message;
    }
  });
}
