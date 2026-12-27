"use strict";

const $ = (id) => document.getElementById(id);
let registering = true;
let currentResult = "";

function notify(message, error = false) {
  const notice = $("notice");
  notice.textContent = message;
  notice.classList.toggle("error", error);
  notice.hidden = !message;
  if (message) notice.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

async function api(path, method = "GET", data = undefined) {
  const options = { method, credentials: "same-origin", headers: {} };
  if (data !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Нет связи с сервером. Проверьте, запущено ли приложение.");
  }
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error("Сервер вернул неожиданный ответ.");
  }
  if (!response.ok) throw new Error(body.error || "Не удалось выполнить запрос.");
  return body;
}

function showResult(text) {
  currentResult = text;
  $("result").textContent = text || "Здесь появится описание товара.";
  $("copy").disabled = !text;
}

function setAuthMode(isRegistering) {
  registering = isRegistering;
  $("show-register").classList.toggle("active", registering);
  $("show-login").classList.toggle("active", !registering);
  $("show-register").setAttribute("aria-pressed", String(registering));
  $("show-login").setAttribute("aria-pressed", String(!registering));
  $("auth-submit").textContent = registering ? "Создать аккаунт" : "Войти";
  $("password").autocomplete = registering ? "new-password" : "current-password";
}

async function perform(button, action) {
  button.disabled = true;
  try {
    await action();
  } catch (error) {
    notify(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function renderHistory(items) {
  const list = $("history-list");
  list.replaceChildren();
  $("empty").hidden = items.length > 0;
  for (const item of items) {
    const article = document.createElement("article");
    article.className = "history-item";
    const top = document.createElement("div");
    top.className = "history-top";
    const title = document.createElement("h4");
    title.textContent = item.product;
    const actions = document.createElement("div");
    actions.className = "history-actions";

    const open = document.createElement("button");
    open.type = "button";
    open.className = "button secondary small";
    open.textContent = "Открыть";
    open.addEventListener("click", () => {
      showResult(item.result);
      $("result").scrollIntoView({ behavior: "smooth", block: "center" });
    });

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "button secondary small";
    remove.textContent = "Удалить";
    remove.addEventListener("click", () => perform(remove, async () => {
      await api(`/api/items/${item.id}`, "DELETE");
      if (currentResult === item.result) showResult("");
      await refresh();
      notify("Описание удалено.");
    }));

    const text = document.createElement("p");
    text.textContent = item.result;
    const meta = document.createElement("small");
    meta.className = "hint";
    meta.textContent = `${new Date(item.created_at).toLocaleString("ru-RU")} · ${item.mode === "demo" ? "Демо" : "AI"}`;

    actions.append(open, remove);
    top.append(title, actions);
    article.append(top, text, meta);
    list.append(article);
  }
}

async function refresh() {
  const state = await api("/api/state");
  const loggedIn = Boolean(state.user);
  $("auth-panel").hidden = loggedIn;
  $("app-panel").hidden = !loggedIn;
  $("account").hidden = !loggedIn;
  $("workspace-title").textContent = loggedIn ? "Создайте описание товара" : "Войдите или создайте аккаунт";
  $("account-email").textContent = loggedIn ? state.user.email : "";
  $("mode").hidden = false;
  $("mode").textContent = state.mode === "demo"
    ? "Демонстрационный режим: текст собирается по шаблону без обращения к AI."
    : "Подключён AI: данные товара отправляются настроенному провайдеру модели.";
  $("usage").textContent = `Использовано в этом месяце: ${state.used} из ${state.limit}.`;
  $("pricing-limit").textContent = `До ${state.limit} описаний в месяц для каждого аккаунта. История сохраняется в личном кабинете.`;

  if (state.payment_url) {
    $("payment-link").href = state.payment_url;
    $("payment-link").hidden = false;
    $("payment-wait").hidden = true;
  }
  renderHistory(state.items);
}

$("show-register").addEventListener("click", () => setAuthMode(true));
$("show-login").addEventListener("click", () => setAuthMode(false));

$("auth-form").addEventListener("submit", (event) => {
  event.preventDefault();
  perform($("auth-submit"), async () => {
    await api(registering ? "/api/register" : "/api/login", "POST", {
      email: $("email").value,
      password: $("password").value,
    });
    $("password").value = "";
    showResult("");
    await refresh();
    notify("");
  });
});

$("logout").addEventListener("click", () => perform($("logout"), async () => {
  await api("/api/logout", "POST", {});
  showResult("");
  $("generate-form").reset();
  setAuthMode(false);
  await refresh();
  notify("Вы вышли из аккаунта.");
}));

$("fill-demo").addEventListener("click", () => {
  $("product").value = "Керамическая кружка «Утро»";
  $("details").value = "Белая керамика, объём 300 мл, широкая ручка. Можно мыть в посудомоечной машине";
  $("tone").value = "friendly";
});

$("generate-form").addEventListener("submit", (event) => {
  event.preventDefault();
  perform($("generate"), async () => {
    $("generate").textContent = "Создаём…";
    try {
      const data = await api("/api/generate", "POST", {
        product: $("product").value,
        details: $("details").value,
        tone: $("tone").value,
      });
      showResult(data.item.result);
      await refresh();
      notify("Описание создано и сохранено.");
    } finally {
      $("generate").textContent = "Создать описание";
    }
  });
});

$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(currentResult);
    notify("Текст скопирован.");
  } catch {
    notify("Не удалось скопировать автоматически. Выделите текст результата и скопируйте его вручную.", true);
  }
});

$("waitlist-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const button = event.submitter || $("waitlist-form").querySelector("button");
  perform(button, async () => {
    const data = await api("/api/waitlist", "POST", {
      email: $("waitlist-email").value,
      consent: $("consent").checked,
    });
    $("waitlist-message").textContent = data.message;
    $("waitlist-form").reset();
  });
});

$("payment-link").addEventListener("click", () => {
  api("/api/payment-click", "POST", {}).catch(() => {});
});

refresh().catch((error) => notify(error.message, true));
