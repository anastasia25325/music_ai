const registerForm = document.getElementById("registerForm");
const messageEl = document.getElementById("message");

if (registerForm) {
  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    messageEl.innerText = "";

    const username = document.getElementById("username").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    if (username.length < 3) {
      messageEl.innerText = "Логин должен содержать минимум 3 символа.";
      return;
    }

    if (!email.includes("@")) {
      messageEl.innerText = "Введите корректный email.";
      return;
    }

    if (password.length < 6) {
      messageEl.innerText = "Пароль должен содержать минимум 6 символов.";
      return;
    }

    try {
      const registerResponse = await fetch("/api/register", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ username, email, password }),
      });

      const registerData = await registerResponse.json();

      if (!registerResponse.ok) {
        if (Array.isArray(registerData.detail)) {
          messageEl.innerText = registerData.detail
            .map((err) => err.msg)
            .join(" | ");
        } else {
          messageEl.innerText = registerData.detail;
        }
        return;
      }

      const loginResponse = await fetch("/api/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ username, password }),
      });

      const loginData = await loginResponse.json();

      if (!loginResponse.ok) {
        messageEl.innerText =
          "Регистрация прошла, но автоматический вход не удался.";
        return;
      }

      localStorage.setItem("token", loginData.access_token);
      window.location.href = "/";
    } catch (error) {
      messageEl.innerText = "Ошибка сети: " + error.message;
    }
  });
}
