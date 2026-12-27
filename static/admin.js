"use strict";
const userList = () => S.users.filter((u) => u.role == "Instructor");
const siteOptions = () => S.sites.map((s) => [s.id, s.area + " · " + s.name]);
const termOptions = () => S.terms.map((t) => [t.id, t.name]);
const currentTerm = () =>
  S.terms.find((t) => t.start <= S.today && t.end >= S.today);
const newBtn = (title, fn) => btn(title, fn, "Plus", "primary");
const instructors = () =>
  table(
    ["Nombre", "Código", "Ubicación vigente", "Tareas", "Estado", ""],
    userList().map((u) => {
      let a = S.assignments.find(
        (x) => x.term == currentTerm()?.id && x.who == u.id,
      );
      return [
        text(h(u.name), h(u.email)),
        h(u.staff),
        nm("sites", a?.site),
        a?.tasks.split(",").length || 0,
        pill(u.active ? "Activo" : "Inactivo"),
        actions(
          btn("Asignar", () => assignment(u), "BookOpen", "tiny"),
          btn("Perfil", () => person(u), "User", "tiny"),
        ),
      ];
    }),
  );
function person(u) {
  let jobs = S.jobs.filter((j) => j.who == u.id),
    loans = S.loans.filter((l) => jobs.some((j) => j.id == l.job)),
    hours =
      sum(
        loans
          .filter((l) => l.ended)
          .map((l) => new Date(l.ended) - new Date(l.started)),
      ) / 3600000;
  dialog(
    u.name,
    text(h(u.staff), h(u.email)) +
      actions(
        btn("Asignar semestre", () => assignment(u), "CalendarPlus"),
        btn("Restablecer clave", () => access(u, true), "KeyRound"),
        btn(
          u.active ? "Desactivar" : "Reactivar",
          () => access(u, false),
          "User",
          u.active ? "danger" : "",
        ),
      ) +
      tip(
        `${count(jobs, "Finalizada")} actividades finalizadas · ${count(jobs, "Inconclusa")} inconclusas · ${loans.filter((l) => !l.ended).length} unidades en uso · ${hours.toFixed(1)} horas de préstamos terminados. Los tiempos simultáneos se suman por unidad.`,
      ) +
      table(
        ["Semestre", "Ubicación", "Tareas"],
        S.assignments
          .filter((x) => x.who == u.id)
          .map((x) => [
            nm("terms", x.term),
            nm("sites", x.site),
            x.tasks
              .split(",")
              .map((t) => h(find("tasks", t).major) + " · " + nm("tasks", t))
              .join(", "),
          ]),
      ) +
      jobTable(jobs),
    null,
    null,
    true,
  );
}
function access(u, reset) {
  dialog(
    u.name,
    (reset
      ? field("Nueva contraseña temporal", "pass", "", "text", "minlength=10")
      : tip(
          u.active
            ? "Se cerrará el acceso y se conservarán todos los préstamos pendientes."
            : "El instructor podrá volver a ingresar.",
        )) + protect(),
    (d) => cmd("access", { ...d, who: u.id }),
    reset ? "Restablecer clave" : u.active ? "Desactivar" : "Reactivar",
  );
}
function assignment(u = null) {
  let title = u ? "Asignar · " + u.name : "Nuevo instructor",
    ready = S.terms.length && S.sites.length && S.tasks.length;
  if (u && !ready)
    return toast("Crea el semestre, al menos una ubicación y una tarea.", true);
  let head = u
    ? ""
    : identity() +
      btn(
        "Generar clave temporal",
        () => {
          $("dialog [name=pass]").value =
            crypto.randomUUID().slice(0, 16) + "A!";
          $("dialog [name=pass]").type = "text";
        },
        "KeyRound",
        "tiny",
      ) +
      tip(
        "Entrega la contraseña de forma privada. Se pedirá cambiarla al ingresar.",
      );
  dialog(
    title,
    head +
      (ready
        ? select(
            "Semestre",
            "term",
            u ? termOptions() : [["", "Asignar después"], ...termOptions()],
            currentTerm()?.id || "",
            !u,
          ) + "<div id='allocation'></div>"
        : tip(
            "Puedes asignar la ubicación y las tareas después de crear el semestre.",
          )),
    (d) => {
      if (
        $$("dialog [name=degree]:checked").some(
          (el) => !el.closest(".item").querySelector("[name=allowed]:checked"),
        )
      )
        return error("Elige una tarea por cada carrera marcada.");
      let tasks = $$("dialog [name=allowed]:checked").map((t) => +t.value);
      return cmd(u ? "assign" : "user", { ...d, who: u?.id, tasks });
    },
    u ? "Guardar asignación" : "Crear instructor",
  );
  if (!ready) return;
  function draw() {
    let term = +$("dialog [name=term]").value,
      a = S.assignments.find((x) => x.term == term && x.who == u?.id);
    let allowed = a?.tasks.split(",").map(Number) || [];
    let sites = siteOptions().filter(
      ([v]) =>
        !S.assignments.some(
          (x) => x.term == term && x.site == v && x.who != u?.id,
        ),
    );
    $("#allocation").innerHTML = term
      ? select(
          "Ubicación exclusiva",
          "site",
          [["", "Elige una ubicación libre"], ...sites],
          a?.site,
        ) +
        "<h3>Carreras que enseña</h3><small>Elige las carreras y marca al menos una tarea de cada una.</small>" +
        [...new Set(S.tasks.map((t) => t.major))]
          .map((m) => {
            let ts = S.tasks.filter((t) => t.major === m),
              on = ts.some((t) => allowed.includes(t.id));
            return `<div class="item"><label class="check"><input type="checkbox" name="degree" ${on ? "checked" : ""}>${h(m)}</label><div class="subjects" ${on ? "" : "hidden"}>${ts.map((t) => `<label class="check"><input type="checkbox" name="allowed" value="${t.id}" ${allowed.includes(t.id) ? "checked" : ""}>${text(h(t.name), h(t.module))}</label>`).join("")}</div></div>`;
          })
          .join("") +
        (a
          ? tip(
              "Asignación previa · " +
                nm("sites", a.site) +
                " · " +
                allowed
                  .map(
                    (k) => h(find("tasks", k).major) + " · " + nm("tasks", k),
                  )
                  .join(", ") +
                ". Se reemplazarán los permisos. Revisa las reservas y prácticas abiertas antes de guardar.",
              true,
            ) + protect()
          : "")
      : "";
  }
  $("#allocation").onchange = (e) => {
    if (e.target.name === "degree") {
      let box = e.target.closest(".item").querySelector(".subjects");
      box.hidden = !e.target.checked;
      if (box.hidden)
        box.querySelectorAll("input").forEach((x) => (x.checked = false));
    }
  };
  $("dialog [name=term]").onchange = draw;
  draw();
}
function newTerm() {
  dialog(
    "Nuevo semestre",
    field("Nombre del periodo", "name") +
      two(
        field("Inicio", "start", S.today, "date"),
        field("Fin", "end", "", "date"),
      ) +
      select(
        "Copiar asignaciones",
        "copy",
        [["", "Comenzar vacío"], ...termOptions()],
        "",
        true,
      ) +
      tip(
        "Los periodos no pueden superponerse. Al cambiar de semestre se conservan las devoluciones pendientes.",
      ),
    (d) => cmd("term", d),
  );
}
function newTask() {
  dialog(
    "Nueva tarea",
    field(
      "Carrera · escribe una nueva o elige una existente",
      "major",
      "",
      "text",
      'list="majors" maxlength="90" placeholder="Ej. Mecatrónica"',
    ) +
      '<datalist id="majors">' +
      opts([...new Set(S.tasks.map((t) => t.major))]) +
      "</datalist>" +
      field("Módulo académico", "module") +
      field("Nombre de la tarea", "name") +
      area(
        "Resultado esperado y límites de la intervención",
        "expected",
        "",
        false,
      ) +
      tip(
        "La autorización se aplica a la tarea. El instructor elige las herramientas necesarias en cada práctica.",
      ),
    (d) => cmd("task", d),
  );
}
function newSite() {
  dialog(
    "Nueva ubicación",
    field("Área", "area") +
      field("Sección o puesto exacto", "name") +
      tip("Cada puesto admite un instructor por semestre."),
    (d) => cmd("site", d),
  );
}
function limits(people = []) {
  return `<div class="item"><label class="check"><input type="checkbox" id="exclusive" ${people.length ? "checked" : ""}> Limitar a instructores específicos</label><small>Sin marcar, cualquier instructor puede usar estas unidades en una práctica autorizada.</small>
<div id="people" ${people.length ? "" : "hidden"}>${
    userList()
      .map(
        (x) =>
          `<label class="check"><input name="person" type="checkbox" value="${x.id}" ${people.includes(x.id) ? "checked" : ""}>${text(h(x.name), h(x.staff) + (x.active ? "" : " · Inactivo"))}</label>`,
      )
      .join("") || tip("Primero crea una cuenta de instructor.")
  }</div></div>`;
}
document.addEventListener("change", (e) => {
  if (e.target.id == "exclusive") $("#people").hidden = !e.target.checked;
});
function accessData() {
  let exclusive = $("#exclusive").checked;
  let people = exclusive
    ? $$("[name=person]:checked").map((el) => +el.value)
    : [];
  if (exclusive && !people.length)
    throw Error("Selecciona uno o más instructores.");
  return { exclusive, people };
}
function stock(typ = null) {
  let head = typ
    ? tip("Agregar al tipo " + desc(typ))
    : select("Tipo de recurso", "kind", [
        "Herramienta",
        "Equipo",
        "Vehículo",
        "Máquina fija",
      ]) +
      field("Nombre", "name") +
      two(
        field("Marca y modelo", "model", "", "text", "optional"),
        field("Ubicación de almacenamiento", "place", "Almacén central"),
      ) +
      "<div id='fixed'></div>" +
      field("Notas o composición del juego", "notes", "", "text", "optional");
  dialog(
    "Ingresar unidades",
    head +
      tip(
        "Usa la marca que el taller escribió en cada pieza. Ingresa un código por línea o pega una columna desde Excel. Se conservan los ceros iniciales.",
      ) +
      '<label>Códigos internos · uno por unidad<textarea required name="codes" autocomplete="off" placeholder="DEMO-A001&#10;DEMO-A002&#10;DEMO-A003" maxlength="42000"></textarea></label>' +
      '<strong id="total"></strong>' +
      limits(),
    (d) => {
      let codes = d.codes
        .split(/\r?\n/)
        .map((x) => x.trim())
        .filter(Boolean);
      return cmd("stock", { ...d, ...accessData(), type: typ?.id, codes });
    },
    "Guardar lote",
  );
  if (!typ)
    $("dialog [name=kind]").onchange = (e) =>
      ($("#fixed").innerHTML =
        e.target.value == "Máquina fija"
          ? select("Ubicación de uso", "site", siteOptions())
          : "");
  let el = $("[name=codes]");
  let list = () =>
    el.value
      .split(/\r?\n/)
      .map((v) => v.trim())
      .filter(Boolean);
  el.oninput = () => {
    let values = list().map((x) => x.toUpperCase()),
      repeated = values.find(
        (x, i) => values.indexOf(x) != i || S.units.some((u) => u.code == x),
      );
    $("#total").textContent = repeated
      ? "Código duplicado · " + repeated
      : values.length +
        " unidades · " +
        values.slice(0, 3).join(" · ") +
        (values.length > 3 ? " …" : "");
    el.setCustomValidity(
      repeated ? "Hay un código duplicado. Corrígelo para continuar." : "",
    );
  };
  if (typ) el.focus();
  if (!typ) $("dialog [name=name]").focus();
}
function unitView(u) {
  let t = find("types", u.type),
    loans = S.loans.filter((l) => l.unit == u.id),
    last = loans[0],
    j = find("jobs", u.job),
    inc = S.cases.find((x) => x.unit == u.id && !x.closed);
  function action(op, tit, detail) {
    dialog(
      tit,
      tip(label(u) + "<br>" + detail, true) +
        (op == "label" ? field("Nuevo código interno", "code") : "") +
        protect(),
      (d) => cmd(op, { ...d, unit: u.id }),
      tit,
    );
  }
  dialog(
    "Ficha · " + u.code,
    `<div class="row">${text(desc(t), h(t.place))}${pill(u.status)}</div>` +
      tip(
        `${loans.length} retiros · ${(sum(loans.filter((l) => l.ended).map((l) => new Date(l.ended) - new Date(l.started))) / 3600000).toFixed(2)} h de préstamos cerrados · ${S.cases.filter((x) => x.unit === u.id).length} incidencias<br>Condición · ${h(u.condition)} ${h(u.note)}<br>${h(t.notes)}`,
      ) +
      (j
        ? btn(
            id(j.id) + " · " + find("users", j.who).name,
            () => jobView(j),
            "ArrowRight",
          )
        : "") +
      (inc ? btn("Ver incidencia", () => caseView(inc), "TriangleAlert") : "") +
      tip(
        "Acceso · " +
          (u.people.length
            ? u.people.map((v) => nm("users", v)).join(", ")
            : "Todos los instructores"),
      ) +
      (u.status == "Disponible"
        ? actions(
            btn(
              "Editar permisos",
              () =>
                dialog(
                  "Permisos · " + u.code,
                  limits(u.people) + protect(),
                  (d) => cmd("limit", { ...d, unit: u.id, ...accessData() }),
                ),
              "LockKeyhole",
            ),
            btn(
              "Enviar a revisión",
              () =>
                action(
                  "inspect",
                  "Enviar a revisión",
                  "Se impedirá el retiro hasta la resolución.",
                ),
              "Wrench",
            ),
            btn(
              "Cambiar código",
              () =>
                action(
                  "label",
                  "Cambiar código",
                  "El código anterior no se podrá volver a utilizar.",
                ),
              "Tag",
            ),
            btn(
              "Dar de baja",
              () =>
                action(
                  "retire",
                  "Dar de baja",
                  "Esta unidad saldrá de circulación de forma permanente.",
                ),
              "Trash2",
              "danger",
            ),
          )
        : "") +
      "<h3>Préstamos individuales</h3>" +
      table(
        ["Instructor", "Actividad", "Inicio", "Fin", "Declaración"],
        loans.map((l) => [
          nm("users", find("jobs", l.job).who),
          btn(id(l.job), () => jobView(find("jobs", l.job)), "", "tiny"),
          dt(l.started),
          dt(l.ended),
          text(h(l.final), h(l.note)),
        ]),
      ) +
      "<h3>Historial de la unidad</h3>" +
      history(S.events.filter((e) => e.unit === u.id)),
    null,
    null,
    true,
  );
}
function unitsTable(us) {
  return table(
    ["Código", "Recurso", "Estado", "Condición", "Asignado a", ""],
    us.map((u) => [
      h(u.code),
      text(
        nm("types", u.type),
        u.people.length
          ? "Exclusivo · " + u.people.map((v) => nm("users", v)).join(", ")
          : "General",
      ),
      pill(u.status),
      h(u.condition),
      u.job ? nm("users", find("jobs", u.job).who) : "—",
      btn("Ficha", () => unitView(u), "ArrowRight", "tiny"),
    ]),
  );
}
function inventory() {
  let lines = S.types.map((t) => {
    let us = S.units.filter((u) => u.type == t.id),
      n = (s) => count(us, s);
    return [
      text(desc(t), h(t.kind) + " · " + h(t.place)),
      us.length - n("Baja"),
      n("Disponible"),
      n("Reservado"),
      n("En uso"),
      n("En revisión") + n("Mantenimiento"),
      actions(
        btn(
          "Ver",
          () => dialog(t.name, searchable(unitsTable(us)), null, null, true),
          "",
          "tiny",
        ),
        btn("Añadir", () => stock(t), "Plus", "tiny"),
      ),
    ];
  });
  return (
    heading(
      "Inventario",
      "Disponibilidad por tipo y trazabilidad por código interno.",
      newBtn("Ingresar recursos", () => stock()),
    ) +
    section(
      "Existencias",
      searchable(
        table(
          ["Recurso", "Activos", "Libres", "Reserva", "Uso", "Revisión¹", ""],
          lines,
        ),
      ) +
        "<small>¹ Incluye mantenimiento. Las bajas permanecen en el listado individual.</small>",
    ) +
    section(
      "Unidades individuales",
      searchable(
        unitsTable(S.units.filter((u) => !filter || u.status == filter)),
      ),
      actions(
        ...["", "Disponible", "En revisión", "Mantenimiento", "Baja"].map((s) =>
          btn(
            s || "Todas",
            () => go(screen, s),
            "",
            filter == s ? "tiny primary" : "tiny",
          ),
        ),
      ),
    )
  );
}
function caseView(t) {
  let u = find("units", t.unit),
    l = find("loans", t.previous),
    j = find("jobs", l?.job),
    current = find("jobs", t.job);
  let intervened =
    l &&
    S.events.find(
      (e) =>
        e.unit === u.id &&
        e.stamp >= l.ended &&
        e.stamp <= t.created &&
        e.action == "Inspección · Disponible" &&
        e.ticket !== t.id,
    );
  let before = j
    ? `<div class="item"><h3>Devolución anterior</h3>${text(nm("users", j.who) + " · " + dt(l.ended), nm("tasks", j.task) + " · " + nm("sites", j.site))}<p>${h(l.final)} · ${h(l.note)}</p>${btn("Ver actividad y retiros", () => jobView(j), "ClipboardList", "tiny")}</div>`
    : tip("No hay una devolución anterior registrada.");
  let body =
    actions(
      btn(label(u), () => unitView(u), "Tag"),
      pill(t.status),
    ) +
    two(
      before,
      `<div class="item"><h3>Observación · ${h(t.stage)}</h3>${text(nm("users", t.who) + " · " + dt(t.created), h(t.problem))}${current ? btn("Ver actividad", () => jobView(current), "ClipboardList", "tiny") : ""}</div>`,
    ) +
    tip(
      "Contrasta la custodia y el acceso al almacén. El historial por sí solo no demuestra responsabilidad.",
    ) +
    (t.request
      ? tip(
          "Consulta · " +
            h(t.request) +
            "<br>Respuesta · " +
            h(t.answer || "Pendiente"),
        )
      : "");
  if (intervened)
    body += tip(
      "Hay una rehabilitación registrada el " +
        dt(intervened.stamp) +
        ". Revisa el historial antes de consultar al usuario anterior.",
      true,
    );
  if (!t.closed)
    body += actions(
      j && !t.request
        ? btn(
            "Solicitar aclaración",
            () =>
              dialog(
                "Consultar a " + find("users", j.who).name,
                tip("El mensaje aparecerá en su próximo ingreso al sistema.") +
                  protect("Consulta al instructor"),
                (d) => cmd("ask", { ...d, ticket: t.id }),
                "Registrar consulta",
              ),
            "User",
          )
        : "",
      btn(
        "Registrar resolución",
        () =>
          dialog(
            "Inspección y resolución",
            tip(label(u) + " · " + h(u.status)) +
              select("Nuevo estado de la unidad", "status", [
                ["", "Elegir resultado"],
                ["Disponible", "Disponible · verificada como óptima"],
                ["Mantenimiento", "Mantenimiento · mantener bloqueada"],
                ["Baja", "Baja definitiva"],
              ]) +
              protect("Diagnóstico, acciones y motivo del cambio"),
            (d) => cmd("resolve", { ...d, ticket: t.id }),
            "Confirmar resolución",
          ),
        "Check",
        "primary",
      ),
    );
  body += history(S.events.filter((e) => e.ticket === t.id));
  dialog(id(t.id, "INC"), body, null, null, true);
}
function casesTable(arr) {
  return table(
    ["Incidencia", "Unidad", "Reportado por", "Estado", ""],
    arr.map((t) => [
      text(id(t.id, "INC"), dt(t.created)),
      text(label(find("units", t.unit)), h(t.stage)),
      text(
        nm("users", t.who),
        t.answer ? "Respuesta recibida" : t.request ? "Consulta enviada" : "",
      ),
      pill(t.status),
      btn("Revisar", () => caseView(t), "ChevronRight", "tiny"),
    ]),
    "Sin incidencias en esta vista.",
  );
}
function dashboard() {
  let open = S.cases.filter((t) => !t.closed),
    pending = S.jobs.filter((j) => active(j) && j.status != "En curso"),
    n = (s) => count(S.units, s),
    all = S.units.length - n("Baja");
  let steps = [
    ["Registrar semestre", S.terms.length, newTerm],
    ["Crear ubicación", S.sites.length, newSite],
    ["Crear tarea", S.tasks.length, newTask],
    ["Asignar instructor", S.assignments.length, () => go("Instructores")],
    ["Ingresar recursos", all, () => stock()],
  ];
  return (
    heading(
      "Panel del taller",
      currentTerm()
        ? h(currentTerm().name) + " · " + all + " unidades activas"
        : "Todavía no hay un semestre vigente.",
      newBtn("Ingresar recursos", () => stock()),
    ) +
    (steps.every((x) => x[1])
      ? ""
      : section(
          "Primeros pasos",
          actions(
            ...steps.map(([title, n, fn]) =>
              btn(
                title,
                fn,
                n ? "CircleCheck" : "CircleDashed",
                n ? "tiny" : "",
              ),
            ),
          ),
        )) +
    `<div class="metrics">${metric("Disponibles", n("Disponible"), "PackageCheck", () => go("Inventario", "Disponible"), "green")}${metric("En uso", n("En uso"), "Wrench", () => go("Préstamos"))}${metric("Reservadas", n("Reservado"), "CalendarClock", () => go("Reservas"), "orange")}${metric("Incidencias abiertas", open.length, "TriangleAlert", () => go("Incidencias", "open"), "red")}</div>` +
    section(
      "Atención prioritaria",
      casesTable(open.slice(0, 5)),
      btn("Ver incidencias", () => go("Incidencias"), "ArrowRight", "tiny"),
    ) +
    section(
      "Actividades en curso y pendientes",
      jobTable(
        S.jobs
          .filter(active)
          .sort(
            (a, b) =>
              Number(a.status == "En curso") - Number(b.status == "En curso"),
          )
          .slice(0, 6),
      ),
      btn("Ver todas", () => go("Actividades"), "ArrowRight", "tiny"),
    ) +
    section(
      "Últimos movimientos",
      history(S.events.filter((e) => e.action != "Comprobante").slice(0, 6)),
      btn("Historial", () => go("Historial"), "History", "tiny"),
    )
  );
}
function csv(title, heads, lines) {
  const quote = (s) => {
    s = String(s ?? "");
    if (/^[\s]*[=+@-]|^[0][0-9]/.test(s)) s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  };
  let data = [heads, ...lines]
    .map((row) => row.map(quote).join(";"))
    .join("\r\n");
  let el = document.createElement("a");
  el.href = URL.createObjectURL(
    new Blob(["\ufeff" + data], { type: "text/csv;charset=utf-8" }),
  );
  el.download = title + "_" + S.today + ".csv";
  el.click();
  setTimeout(() => URL.revokeObjectURL(el.href), 3000);
}
async function excel() {
  let response = await fetch("/api/excel", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Workshop": "local",
      Authorization: token,
    },
    body: "{}",
  });
  if (!response.ok) {
    if (response.status === 401) return logout("Sesión cerrada");
    throw Error("No se pudo generar el informe. Revisa la terminal.");
  }
  let a = document.createElement("a");
  a.href = URL.createObjectURL(await response.blob());
  a.download = "WORKSHOP_" + (info.demo ? "PRACTICA_" : "") + S.today + ".xlsx";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
function reports() {
  let user = (v) => find("users", v)?.name,
    typ = (u) => find("types", u.type).name;
  let all = [
    [
      "Inventario",
      [
        "Código interno",
        "Recurso",
        "Modelo",
        "Almacén",
        "Estado",
        "Condición",
        "Usuario",
      ],
      S.units.map((u) => [
        u.code,
        typ(u),
        find("types", u.type).model,
        find("types", u.type).place,
        u.status,
        u.condition,
        user(find("jobs", u.job)?.who),
      ]),
    ],
    [
      "Actividades",
      [
        "Actividad",
        "Docente",
        "Semestre",
        "Ubicación",
        "Carrera",
        "Tarea",
        "Grupo",
        "Alumnos",
        "Equipos de alumnos",
        "Inicio",
        "Fin",
        "Estado",
        "Resultado",
        "Adicionales",
        "Pendientes",
      ],
      S.jobs.map((j) => [
        id(j.id),
        user(j.who),
        find("terms", j.term).name,
        find("sites", j.site).name,
        find("tasks", j.task).major,
        find("tasks", j.task).name,
        j.grp,
        j.students,
        j.teams,
        j.started,
        j.finished,
        j.status,
        j.summary,
        j.extra,
        j.pending,
      ]),
    ],
    [
      "Préstamos",
      [
        "Código",
        "Usuario",
        "Actividad",
        "Inicio",
        "Fin",
        "Estado",
        "Observaciones",
      ],
      S.loans.map((l) => [
        find("units", l.unit).code,
        user(find("jobs", l.job).who),
        id(l.job),
        l.started,
        l.ended,
        l.final,
        l.note,
      ]),
    ],
    [
      "Incidencias",
      [
        "Número",
        "Código",
        "Usuario que reporta",
        "Fecha",
        "Etapa",
        "Observación",
        "Estado",
        "Consulta",
        "Respuesta",
        "Resolución",
      ],
      S.cases.map((t) => [
        id(t.id, "INC"),
        find("units", t.unit).code,
        user(t.who),
        t.created,
        t.stage,
        t.problem,
        t.status,
        t.request,
        t.answer,
        t.solution,
      ]),
    ],
    [
      "Historial",
      [
        "Registro",
        "Fecha",
        "Usuario",
        "Acción",
        "Código actual",
        "Actividad",
        "Incidencia",
        "Detalle",
      ],
      S.events.map((e) => [
        e.id,
        e.stamp,
        user(e.who),
        e.action,
        find("units", e.unit)?.code,
        e.job,
        e.ticket,
        e.details,
      ]),
    ],
  ];
  let stats = S.types
    .map((t) => {
      let ids = new Set(S.units.filter((u) => u.type == t.id).map((u) => u.id)),
        ls = S.loans.filter((l) => ids.has(l.unit));
      return [
        desc(t),
        ls.length,
        (
          sum(
            ls
              .filter((l) => l.ended)
              .map((l) => new Date(l.ended) - new Date(l.started)),
          ) / 3600000
        ).toFixed(2),
        S.cases.filter((t) => ids.has(t.unit)).length,
      ];
    })
    .sort((a, b) => b[1] - a[1]);
  return (
    heading(
      "Reportes",
      "Todos los periodos · Libro completo o tablas CSV individuales.",
      btn("Descargar Excel", excel, "Download", "primary"),
    ) +
    section(
      "Descargas",
      actions(...all.map((r) => btn(r[0], () => csv(...r), "Download"))) +
        tip(
          "Los archivos incluyen información interna. Guárdalos en una ubicación restringida.",
        ),
    ) +
    section(
      "Uso acumulado por recurso",
      table(
        ["Recurso", "Retiros", "Horas de préstamos cerrados", "Incidencias"],
        stats,
      ) +
        tip(
          "Las horas corresponden a custodia por unidad. No indican asistencia ni uso efectivo del motor.",
        ),
    ) +
    section("Por instructor", instructors())
  );
}
function adminPage(view) {
  switch (screen) {
    case "Inicio":
      view.innerHTML = dashboard();
      break;
    case "Instructores":
      view.innerHTML =
        heading(
          screen,
          "Cuentas individuales y permisos semestrales.",
          newBtn("Crear instructor", () => assignment()),
        ) + section("Directorio", searchable(instructors()));
      break;
    case "Semestres y tareas":
      view.innerHTML =
        heading(
          screen,
          "Crea tareas reutilizables y asígnalas desde Instructores.",
        ) +
        section(
          "Periodos",
          table(
            ["Semestre", "Inicio", "Fin", "Asignaciones"],
            S.terms.map((t) => [
              h(t.name),
              dt(t.start),
              dt(t.end),
              S.assignments.filter((a) => a.term == t.id).length,
            ]),
          ),
          newBtn("Nuevo semestre", newTerm),
        ) +
        section(
          "Biblioteca de tareas",
          searchable(
            table(
              ["Carrera", "Módulo", "Tarea", "Resultado esperado"],
              S.tasks.map((t) => [
                h(t.major),
                h(t.module),
                h(t.name),
                h(t.expected),
              ]),
            ),
          ),
          newBtn("Nueva tarea", newTask),
        );
      break;
    case "Ubicaciones":
      view.innerHTML =
        heading(
          screen,
          "Un puesto individual por semestre. Los retiros se hacen en el almacén central.",
          newBtn("Nueva ubicación", newSite),
        ) +
        section(
          "Puestos de trabajo",
          table(
            ["Área", "Puesto", "Instructor vigente"],
            S.sites.map((s) => [
              h(s.area),
              h(s.name),
              nm(
                "users",
                S.assignments.find(
                  (a) => a.term == currentTerm()?.id && a.site == s.id,
                )?.who,
              ),
            ]),
          ),
        );
      break;
    case "Inventario":
      view.innerHTML = inventory();
      break;
    case "Actividades":
    case "Reservas":
    case "Préstamos": {
      let list = S.jobs.filter((j) =>
        screen == "Actividades"
          ? true
          : screen == "Reservas"
            ? j.status == "Reservada"
            : active(j) && unitsFor(j).length,
      );
      view.innerHTML =
        heading(
          screen,
          "Abre el detalle para consultar los códigos, la tarea y los movimientos.",
        ) + section("Registros", searchable(jobTable(list)));
      break;
    }
    case "Incidencias":
      view.innerHTML =
        heading(
          screen,
          "Contrasta las declaraciones antes de resolver.",
          btn(
            filter ? "Mostrar todas" : "Solo abiertas",
            () => go(screen, filter ? "" : "open"),
            "ListFilter",
          ),
        ) +
        section(
          "Bandeja",
          searchable(casesTable(S.cases.filter((c) => !filter || !c.closed))),
        );
      break;
    case "Historial":
      view.innerHTML =
        heading(screen, "Las rectificaciones se anexan al registro original.") +
        section("Movimientos", history(S.events, true));
      break;
    case "Reportes":
      view.innerHTML = reports();
      break;
    case "Configuración":
      view.innerHTML =
        heading(screen, "Identidad visual, sesiones y protección de datos.") +
        section(
          "Personalizar el taller",
          brand() +
            btn(
              "Editar preferencias",
              () =>
                dialog("Personalización", branding(), async (d) =>
                  cmd("brand", await upload(d)),
                ),
              "Palette",
              "primary",
            ),
        ) +
        section(
          "Copias de seguridad",
          tip(
            "Se comprueba la base cada hora de operación. Conserva también una copia externa. Ruta local · " +
              (info.demo ? "practica" : "data") +
              "/copias/",
          ) +
            table(
              ["Últimos archivos"],
              S.backups.map((b) => [h(b)]),
            ),
          btn(
            "Crear copia",
            () =>
              dialog("Guardar copia local", pwd(), async (d) => {
                let v = await api("backup", d);
                await refresh();
                toast(v.message);
              }),
            "Database",
          ),
        );
      break;
  }
}
