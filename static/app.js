"use strict";
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)],
  root = $("#root"),
  modal = $("#modal");
let info,
  S,
  admin,
  token = "",
  screen = "Inicio",
  filter = "",
  busy = false,
  functionsMap = {},
  serial = 0,
  expiry = 0,
  ping = 0,
  toastTimer;
const h = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (name, size = 19) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.85" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name] || icons.CircleDashed}</svg>`;
const id = (n, p = "ACT") => p + "-" + String(n).padStart(5, "0"),
  find = (key, v) => S[key]?.find((x) => x.id == v),
  nm = (key, v) => h(find(key, v)?.name || "—"),
  dt = (t) =>
    t
      ? t.slice(0, 10).split("-").reverse().join("/") + " " + t.slice(11, 16)
      : "—",
  first = (x) => x.split(" ")[0],
  sum = (a) => a.reduce((x, y) => x + y, 0),
  count = (list, key) => list.filter((x) => x.status == key).length,
  lower = (x) =>
    String(x)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
const act = (fn) => {
  functionsMap[++serial] = fn;
  return `data-act="${serial}"`;
};
const btn = (label, fn, i = "", cl = "") =>
  `<button type="button" class="${cl}" ${act(fn)}>${i ? icon(i) : ""}${h(label)}</button>`;
const submit = (label, i = "Check") =>
  `<button class="primary" type="submit">${icon(i)}${h(label)}</button>`;
const text = (title, sub = "") =>
  `<div class="name">${title}${sub ? `<small>${sub}</small>` : ""}</div>`;
const actions = (...a) => `<div class="actions">${a.join("")}</div>`;
const pill = (s) =>
  `<span class="pill ${["Disponible", "Finalizada", "Activo", "Óptimo", "Cerrada"].includes(s) ? "good" : ["En curso", "En uso", "Reservada", "Reservado"].includes(s) ? "blue" : ["Mantenimiento", "Borrador", "Continuación"].includes(s) ? "gold" : ["Cancelada", "Baja", "Vencida", "Inactivo"].includes(s) ? "gray" : "bad"}">${h(s)}</span>`;
const tip = (msg, warn = false) =>
  `<div class="tip ${warn ? "warn" : ""}">${icon(warn ? "TriangleAlert" : "Info", 18)}<div>${msg}</div></div>`;
const empty = (msg = "Sin registros por ahora", i = "PackageOpen") =>
  `<div class="empty">${icon(i, 30)}${h(msg)}</div>`;
const field = (title, key, value = "", type = "text", more = "") =>
  `<label>${h(title)}<input autocomplete="off" name="${key}" type="${type}" value="${h(value)}" ${more.includes("optional") ? "" : "required"} ${more}></label>`;
const area = (title, key, value = "", required = true) =>
  `<label>${h(title)}<textarea name="${key}" maxlength="1000" ${required ? "required" : ""}>${h(value)}</textarea></label>`;
const numeric = (t, k, v = 1, max = 999) =>
  field(t, k, v, "number", `min=1 max=${max} step=1`);
const opts = (arr, val) =>
  arr
    .map((x) => {
      let [v, t] = Array.isArray(x) ? x : [x, x];
      return `<option value="${h(v)}" ${v == val ? "selected" : ""}>${h(t)}</option>`;
    })
    .join("");
const select = (title, key, arr, val = "", optional = false) =>
  `<label>${h(title)}<select name="${key}" ${optional ? "" : "required"}>${opts(arr, val)}</select></label>`;
const two = (...xs) => `<div class="two">${xs.join("")}</div>`;
const section = (title, stuff, action = "") =>
  `<section><div class="row"><h2>${h(title)}</h2>${action}</div>${stuff}</section>`;
const pwd = () =>
  field("Contraseña de administrador", "password", "", "password");
const protect = (label = "Motivo obligatorio") => area(label, "reason") + pwd();
const table = (heads, list, note) =>
  list.length
    ? `<div class="scroll"><table><thead><tr>${heads.map((t) => `<th>${h(t)}</th>`).join("")}</tr></thead><tbody>${list.map((r) => `<tr>${r.map((v) => `<td>${v ?? "—"}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
    : empty(note);
function onFind(inp, scope) {
  let term = lower(inp.value);
  for (let r of $$("." + scope + " tbody tr"))
    r.hidden = !lower(r.textContent).includes(term);
}
function searchable(html, placeholder = "Buscar por nombre, código o estado…") {
  let key = "list" + ++serial;
  return `<div class="${key}"><div class="search">${icon("Search")}<input data-find="${key}" placeholder="${placeholder}" aria-label="Buscar" type="search"></div>${html}</div>`;
}
function toast(s, error = false) {
  let el = $("#toast");
  el.textContent = s;
  el.className = error ? "err show" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.className = ""), 5000);
}
function error(msg) {
  let t = modal.open ? $("#modal .error") : $("#root .error");
  if (!t) return toast(msg, true);
  t.textContent = msg;
  t.scrollIntoView({ block: "nearest" });
}
function formdata(f) {
  let d = Object.fromEntries(new FormData(f));
  for (let e of f.elements)
    if (
      e.name &&
      e.name in d &&
      (e.type == "number" || (e.tagName == "SELECT" && /^\d+$/.test(e.value)))
    )
      d[e.name] = +e.value;
  return d;
}
function close() {
  modal.close();
  modal.innerHTML = "";
}
function dialog(title, body, save, label = "Guardar", large = false) {
  modal.className = large ? "large" : "";
  modal.innerHTML = `<form autocomplete="off"><header><h2>${h(title)}</h2>${btn("Cerrar", close, "X", "icon")}</header><div class="content">${body}</div><div class="error" role="alert"></div>${save ? `<footer>${btn("Cancelar", close)}${submit(label)}</footer>` : ""}</form>`;
  if (!modal.open) modal.showModal();
  $("dialog form").onsubmit = (e) => {
    e.preventDefault();
    if (save && !busy)
      Promise.resolve()
        .then(() => save(formdata(e.target), e.target))
        .catch((x) => error(x.message));
  };
}
async function api(path, data = {}) {
  let r = await fetch(
    "/api/" + path,
    path == "info"
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Workshop": "local",
            Authorization: token,
          },
          body: JSON.stringify(data),
        },
  );
  let out = await r.json();
  if (!r.ok) {
    if (r.status == 401 && path != "logout") logout(out.error);
    throw Error(out.error);
  }
  return out;
}
let lastPacket = null;
async function cmd(op, data, after = null, stay = false) {
  if (busy) return;
  busy = true;
  try {
    let sig = JSON.stringify([op, data, S.rev]),
      key = lastPacket?.sig === sig ? lastPacket.key : crypto.randomUUID();
    lastPacket = { sig, key };
    let v = await api("cmd", { op, data, rev: S.rev, token: key });
    lastPacket = null;
    close();
    if ((!admin && !stay) || op == "password") return logout(v.message);
    await refresh();
    toast(v.message);
    if (after) after();
  } catch (e) {
    error(
      e instanceof TypeError
        ? "Se perdió la conexión. Vuelve a intentar sin cambiar la solicitud o revisa el historial."
        : e.message,
    );
  } finally {
    busy = false;
  }
}
async function refresh() {
  S = await api("state");
  admin = S.me.role == "Admin";
  info.brand = S.brand;
  theme();
  go(screen, filter);
}
function logout(message = "") {
  let pending = api("logout").catch(() => {});
  token = "";
  S = null;
  admin = false;
  lastPacket = null;
  screen = "Inicio";
  filter = "";
  close();
  functionsMap = {};
  cart = null;
  loginScreen();
  if (message) toast(message);
}
function theme() {
  let b = info.brand,
    style = document.documentElement.style;
  style.setProperty("--color", b.color);
  style.setProperty("--font", '"' + b.font + '"');
  let rgb = b.color
    .slice(1)
    .match(/../g)
    .map((n) => parseInt(n, 16) / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  let dark = rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722 > 0.18;
  style.setProperty("--ink", dark ? "#101d32" : "white");
  style.setProperty("--link", dark ? "#164778" : b.color);
  document.title = b.title + " · " + b.subtitle;
}
const brand = () =>
  `<div class="brand"><img alt="" src="${info.brand.logo || "/static/marca.svg"}">${text(h(info.brand.title), h(info.brand.subtitle))}</div>`;
function identity() {
  return (
    two(
      field("Nombre completo", "name"),
      field("Código institucional", "staff"),
    ) +
    field("Correo", "email", "", "email") +
    field(
      "Contraseña · mínimo 10 caracteres",
      "pass",
      "",
      "password",
      "minlength=10 maxlength=128",
    )
  );
}
function branding() {
  let b = info.brand;
  return (
    two(
      field("Nombre del sistema", "title", b.title, "text", "maxlength=35"),
      field("Sede o taller", "subtitle", b.subtitle, "text", "maxlength=80"),
    ) +
    two(
      field("Color principal", "color", b.color, "color"),
      select(
        "Tipografía",
        "font",
        ["Manrope", "Segoe UI", "Arial", "Georgia"],
        b.font,
      ),
    ) +
    two(
      numeric("Reserva · minutos", "minutes", b.minutes, 10080),
      numeric("Bloqueo por inactividad · min", "timeout", b.timeout, 30),
    ) +
    field(
      "Logo opcional · PNG o JPG, hasta 1 MB",
      "upload",
      "",
      "file",
      "optional accept='image/jpeg,image/png'",
    ) +
    (b.logo
      ? '<label class="check"><input type="checkbox" name="remove"> Quitar logo actual</label>'
      : "")
  );
}
async function upload(d) {
  if (d.upload?.size) {
    if (d.upload.size > 1000000) throw Error("El logo supera 1 MB.");
    d.logo = await new Promise((ok, no) => {
      let reader = new FileReader();
      reader.onload = () => ok(reader.result);
      reader.onerror = no;
      reader.readAsDataURL(d.upload);
    });
  } else if (d.remove) d.logo = "";
  delete d.upload;
  return d;
}
function changeKey() {
  dialog(
    "Cambiar mi contraseña",
    field("Clave actual", "password", "", "password") +
      field("Nueva contraseña", "pass", "", "password", "minlength=10") +
      field("Repetir contraseña", "again", "", "password"),
    (d) => {
      if (d.pass !== d.again) return error("Las contraseñas no coinciden.");
      return cmd("password", d);
    },
    "Guardar y salir",
  );
}
function loginScreen() {
  if (info.setup) {
    root.innerHTML = `<main class="setup">${brand()}<form id="first"><h1>Configura tu taller</h1><p>Primer inicio · Crea la cuenta de administración local.</p>${identity()}${field("Repetir contraseña", "again", "", "password")}<h2>Identidad y preferencias</h2>${branding()}<div class="error"></div>${submit("Crear taller", "ArrowRight")}</form></main>`;
    $("#first").onsubmit = async (e) => {
      e.preventDefault();
      let d = formdata(e.target);
      try {
        if (d.pass !== d.again) throw Error("Las contraseñas no coinciden.");
        await api("setup", await upload(d));
        location.reload();
      } catch (x) {
        error(x.message);
      }
    };
    return;
  }
  root.innerHTML = `<div class="login"><div class="cover">${brand()}<div><div class="eyebrow">CONTROL DE TALLER</div><h1>Cada herramienta.<br>Cada práctica.</h1><p>Gestiona tus actividades y el equipo del almacén en un solo lugar.</p></div><small>Terminal local &nbsp; / &nbsp; Workshop Asset Manager</small></div><div class="sign"><form autocomplete="off" id="login"><div class="symbol">${icon("Wrench", 30)}</div><h1>Ingresa al taller</h1><p>Usa tu cuenta individual para continuar.</p>${field("Correo institucional", "email", "", "email", 'placeholder="usuario@example.invalid"')}${field("Contraseña", "pass", "", "password", 'placeholder="Ingresa tu contraseña"')}<div class="error" role="alert"></div>${submit("Ingresar", "ArrowRight")}${
    info.demo
      ? `<div class="demo"><b>PRÁCTICA · Datos ficticios</b><p>Elige una cuenta para probar el sistema.</p>${actions(
          ...[["Instructor A","instructora"],["Instructor B","instructorb"],["Admin","admin"]].map(([x, account]) =>
            btn(x, () => {
              $("#login [name=email]").value = account + "@example.invalid";
              $("#login [name=pass]").value = info.demo_password;
            }),
          ),
        )}</div>`
      : `<p class="muted">${icon("ShieldCheck")} Sesión individual en esta computadora.</p>`
  }</form></div></div>`;
  $("#login").onsubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    busy = true;
    try {
      token = (await api("login", formdata(e.target))).token;
      expiry = Date.now() + info.brand.timeout * 60000;
      ping = Date.now();
      await refresh();
    } catch (x) {
      error(x.message);
    } finally {
      busy = false;
    }
  };
}
const navA = [
  ["Inicio", "LayoutDashboard"],
  ["Instructores", "Users"],
  ["Semestres y tareas", "GraduationCap"],
  ["Ubicaciones", "MapPin"],
  ["Inventario", "Boxes"],
  ["Actividades", "ClipboardList"],
  ["Reservas", "CalendarClock"],
  ["Préstamos", "PackageOpen"],
  ["Incidencias", "TriangleAlert"],
  ["Historial", "History"],
  ["Reportes", "ChartColumn"],
  ["Configuración", "Settings"],
];
const navI = [
  ["Inicio", "House"],
  ["Nueva actividad", "CirclePlus"],
  ["Mis actividades", "ClipboardList"],
  ["Reservas", "CalendarClock"],
  ["Devolver", "Undo2"],
  ["Reportar problema", "TriangleAlert"],
  ["Mi historial", "History"],
];
function go(to = "Inicio", f = "", force = false) {
  if (
    !force &&
    $("#basket") &&
    !busy &&
    !modal.open &&
    cart &&
    Object.keys(cart.items).length
  )
    return dialog(
      "¿Salir de la solicitud?",
      tip(
        "Los códigos y cantidades sin confirmar se perderán. La reserva o el borrador original se mantienen.",
      ),
      () => go(to, f, true),
      "Salir sin guardar",
    );
  if (!S) return;
  close();
  functionsMap = {};
  screen = to;
  filter = f;
  if (S.me.change) {
    root.innerHTML = `<main class="setup">${brand()}<section><h1>Activa tu cuenta</h1><p>Reemplaza la clave temporal antes de ingresar.</p>${actions(
      btn("Cambiar contraseña", changeKey, "KeyRound", "primary"),
      btn("Salir", () => logout()),
    )}</section></main>`;
    changeKey();
    return;
  }
  let nav = admin ? navA : navI;
  root.innerHTML = `<div class="shell"><aside>${brand()}<div class="navlabel">${admin ? "Administración" : "Instructor"}</div><nav>${nav.map(([name, i]) => btn(name, () => go(name), i, to === name ? "selected" : "")).join("")}</nav><div class="bottom">${btn("Mi contraseña", changeKey, "KeyRound")}${btn("Cerrar sesión", () => logout(), "LogOut")}</div></aside><main><header>${actions(
    btn(
      "Menú",
      () => document.body.classList.toggle("open"),
      "Menu",
      "icon onlymobile",
    ),
    text(
      h(S.me.name),
      admin ? "Administración" : nm("sites", S.assignment?.site),
    ),
  )}${actions(
    info.demo ? '<b class="practice">PRÁCTICA</b>' : "",
    `<span class="date">${icon("CalendarDays", 16)}${dt(S.today)}</span>`,
    btn(
      "Actualizar",
      () =>
        $("#basket")
          ? dialog(
              "¿Actualizar la terminal?",
              tip("Se quitarán los códigos que aún no confirmes."),
              () => {
                close();
                return refresh();
              },
              "Actualizar",
            )
          : refresh(),
      "RefreshCw",
      "icon",
    ),
    btn("Salir", () => logout(), "LogOut", "exit"),
  )}</header><article><div class="error"></div><div id="view"></div></article></main></div>`;
  document.body.classList.remove("open");
  let view = $("#view");
  if (admin) adminPage(view);
  else instructorPage(view);
  window.scrollTo(0, 0);
}
function heading(t, sub, buttons = "") {
  return `<div class="row title"><div><h1>${h(t)}</h1><p>${sub}</p></div>${buttons}</div>`;
}
function metric(label, n, i, fn, style = "") {
  return `<button class="metric ${style}" ${act(fn)}><span>${icon(i)}${h(label)}</span><b>${n}</b>${icon("ArrowUpRight")}</button>`;
}
function history(events, edit = false) {
  return searchable(
    table(
      [
        "Fecha y hora",
        "Movimiento",
        ...(admin ? ["Responsable"] : []),
        "Código",
        "Actividad",
        "Detalle",
        ...(edit ? [""] : []),
      ],
      events.map((e) => [
        dt(e.stamp),
        h(e.action),
        ...(admin ? [e.who ? nm("users", e.who) : "Sistema"] : []),
        h(find("units", e.unit)?.code || "—"),
        e.job ? id(e.job) : "—",
        h(e.details),
        ...(edit
          ? [
              btn(
                "Anexar",
                () =>
                  dialog(
                    "Anexar rectificación",
                    tip(
                      `#${e.id} · ${h(e.action)} · ${h(e.details)}<br>Se conserva el movimiento original. Esta nota no altera las existencias.`,
                    ) +
                      area("Corrección", "new") +
                      protect(),
                    (d) => cmd("correct", { ...d, event: e.id }),
                  ),
                "Pencil",
                "tiny",
              ),
            ]
          : []),
      ]),
    ),
  );
}
document.addEventListener("click", async (e) => {
  let b = e.target.closest("[data-act]");
  if (!b || busy) return;
  try {
    await functionsMap[b.dataset.act]?.(b);
  } catch (x) {
    error(x.message);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.dataset.find) onFind(e.target, e.target.dataset.find);
});
for (let type of ["keydown", "pointerdown", "input"])
  document.addEventListener(
    type,
    () => {
      if (!token) return;
      if (Date.now() > expiry) return logout("Sesión cerrada por inactividad.");
      expiry = Date.now() + info.brand.timeout * 60000;
      if (Date.now() - ping > 15000) {
        ping = Date.now();
        api("ping").catch(() => {});
      }
    },
    true,
  );
setInterval(() => {
  if (token && Date.now() > expiry) logout("Sesión cerrada por inactividad.");
}, 1000);
window.addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
window.addEventListener("DOMContentLoaded", async () => {
  try {
    info = await api("info");
    theme();
    loginScreen();
  } catch (e) {
    root.textContent =
      "No se pudo abrir el taller. Comprueba la terminal y actualiza.";
  }
});
