"use strict";
let cart = null;
const active = (j) =>
  ["En curso", "Inconclusa", "Suspendida", "Continuación"].includes(j.status);
const unitsFor = (j) => S.units.filter((u) => u.job === j.id);
const desc = (t) => h(t.name) + (t.model ? " · " + h(t.model) : "");
const label = (u) => h(u.code) + " · " + nm("types", u.type);
const editable = (j) =>
  S.assignment?.tasks.includes(j.task) &&
  S.assignment.site == j.site &&
  S.assignment.term == j.term;
function jobTable(list, mode = "") {
  return table(
    [
      "Actividad",
      "Tarea y grupo",
      ...(admin ? ["Instructor"] : []),
      "Ubicación",
      "Estado",
      "Unidades",
      "",
    ],
    list.map((j) => [
      text(id(j.id), dt(j.created)),
      text(
        nm("tasks", j.task),
        h(find("tasks", j.task).major) + " · " + h(j.grp),
      ),
      ...(admin ? [nm("users", j.who)] : []),
      nm("sites", j.site),
      text(
        pill(j.status),
        j.expires ? "Hasta " + dt(j.expires) : j.due ? dt(j.due) : "",
      ),
      unitsFor(j).length,
      btn(
        mode == "return" ? "Devolver" : "Ver detalle",
        () => (mode == "return" ? returnPage(j) : jobView(j)),
        "ChevronRight",
        "tiny",
      ),
    ]),
    "No hay actividades para esta vista.",
  );
}
function jobView(j) {
  let items = unitsFor(j),
    buttons = [],
    loans = S.loans.filter((l) => l.job == j.id),
    t = find("tasks", j.task);
  if (!admin) {
    if (editable(j)) {
      if (j.status == "Borrador")
        buttons.push(btn("Retomar", () => openCart(j), "Pencil", "primary"));
      if (j.status == "Reservada")
        buttons.push(
          btn("Retirar reserva", () => openCart(j), "Tag", "primary"),
        );
      if (j.status == "En curso")
        buttons.push(btn("Retiro adicional", () => openCart(j), "Plus"));
      if (active(j) && j.status != "En curso")
        buttons.push(
          btn("Reanudar", () => cmd("resume", { job: j.id }), "RefreshCw"),
        );
      if (loans.length)
        buttons.push(btn("Reutilizar lista", () => newJob(j), "RotateCcw"));
    }
    if (active(j)) {
      if (items.length)
        buttons.push(btn("Devolver", () => returnPage(j), "Undo2", "primary"));
      buttons.push(
        btn("Registrar cierre o pendiente", () => finish(j), "ClipboardCheck"),
      );
    }
  } else if (items.length && active(j))
    buttons.push(btn("Recibir por excepción", () => returnPage(j), "Undo2"));
  if (["Borrador", "Reservada"].includes(j.status))
    buttons.push(
      btn(
        "Cancelar " + j.status.toLowerCase(),
        () =>
          dialog(
            "Cancelar solicitud",
            tip(
              j.status == "Reservada"
                ? "Se liberarán solo las unidades aún reservadas."
                : "El borrador no modifica existencias.",
            ) + (admin ? protect() : ""),
            (d) => cmd(admin ? "cancel_admin" : "cancel", { ...d, job: j.id }),
            "Sí, cancelar",
          ),
        "X",
        "danger",
      ),
    );
  let body = `<div class="row"><h2>${h(t.major)} · ${h(t.name)}</h2>${pill(j.status)}</div><p>${admin ? nm("users", j.who) + " · " : ""}${nm("sites", j.site)} · ${nm("terms", j.term)} · ${h(j.grp)} · ${j.students} alumnos · ${j.teams} grupos</p>${actions(...buttons)}`;
  if (t.expected) body += tip(h(t.expected));
  if (j.summary)
    body += tip(
      `${h(j.summary)}<br>Intervenciones adicionales · ${h(j.extra)}<br>${h(j.pending)} ${j.due ? dt(j.due) : ""}`,
    );
  if (j.status == "Borrador")
    body += table(
      ["Recurso", "Cantidad"],
      JSON.parse(j.cart).map((r) => [nm("types", r.type), r.qty]),
    );
  if (j.status == "Reservada")
    body +=
      tip("Retira antes de " + dt(j.expires)) +
      table(
        ["Reserva", "Estado"],
        items.map((u) => [label(u), pill(u.status)]),
      );
  if (loans.length)
    body += table(
      ["Unidad", "Retiro conforme", "Devolución", "Condición"],
      loans.map((l) => [
        label(find("units", l.unit)),
        dt(l.started),
        dt(l.ended),
        text(h(l.final || "En uso"), h(l.note)),
      ]),
    );
  body +=
    "<h3>Movimientos</h3>" + history(S.events.filter((e) => e.job == j.id));
  dialog(id(j.id), body, null, null, true);
}
function finish(j) {
  let left = unitsFor(j).length;
  dialog(
    "Cierre de actividad",
    tip(
      h(
        find("tasks", j.task).expected ||
          "Revisa las herramientas, el área y los componentes.",
      ),
    ) +
      (left
        ? tip(
            "Hay " +
              left +
              " unidades en uso. Registra un pendiente o devuélvelas antes de finalizar.",
            true,
          )
        : "") +
      select("Resultado", "status", [
        ...(left ? [] : ["Finalizada"]),
        "Continuación",
        "Inconclusa",
        "Suspendida",
      ]) +
      area("Trabajo realizado y estado final del espacio", "summary") +
      select("¿Hubo intervenciones adicionales?", "choice", [
        ["", "Selecciona una opción"],
        "No",
        "Sí",
      ]) +
      '<div id="extra"></div><div id="pending"></div>',
    (d) =>
      cmd("finish", {
        ...d,
        job: j.id,
        extra: d.choice == "No" ? "No" : d.extra,
      }),
    "Declarar y salir",
  );
  let update = () => {
    $("#pending").innerHTML =
      $("dialog [name=status]").value == "Finalizada"
        ? ""
        : area("Motivo, piezas, ubicación y trabajo pendiente", "pending") +
          field(
            "Fecha prevista de continuación",
            "due",
            "",
            "date",
            $("dialog [name=status]").value == "Continuación" ? "" : "optional",
          );
  };
  $("dialog [name=status]").onchange = update;
  update();
  $("dialog [name=choice]").onchange = (e) =>
    ($("#extra").innerHTML =
      e.target.value == "Sí"
        ? area("Describe las intervenciones y los equipos", "extra")
        : "");
}
function reportedInCart(u, j) {
  let old = cart;
  let items = { ...old.items };
  let keep = old.picked.filter((k) => k !== u.id);
  return () => {
    let job = j ? find("jobs", j.id) : null;
    if (job?.status == "Borrador" && old.reserved)
      items = Object.fromEntries(
        JSON.parse(job.cart).map((r) => [r.type, r.qty]),
      );
    openCart(job, old.meta, items, keep);
  };
}
function prior(u) {
  return u.last
    ? "Última devolución · " + dt(u.last.ended) + " · " + h(u.last.final)
    : "Sin devolución anterior";
}
function report(u, j = null) {
  let preparing = !!$("#basket");
  dialog(
    "Reportar antes de aceptar",
    text(label(u), prior(u) + "<br>Condición actual · " + h(u.condition)) +
      tip(
        "Esta unidad quedará en revisión. No se te asignará su retiro. El administrador podrá contrastar las declaraciones.",
        true,
      ) +
      select("Problema", "kind", [
        "No enciende",
        "Funcionamiento defectuoso",
        "Daño físico",
        "Componentes faltantes",
        "Desgaste",
        "Otro",
      ]) +
      area("¿Qué observaste?", "note"),
    (d) =>
      cmd(
        "report",
        { unit: u.id, job: j?.id || null, problem: d.kind + " · " + d.note },
        preparing ? reportedInCart(u, j) : null,
        preparing,
      ),
    "Bloquear y reportar",
  );
}
function newJob(previous = null) {
  close();
  let a = S.assignment;
  if (!a) return toast("Falta una asignación semestral vigente.", true);
  let ts = S.tasks.filter((t) => a.tasks.includes(t.id)),
    site = find("sites", a.site);
  dialog(
    "Nueva actividad",
    tip(`${h(site.area)} · <b>${h(site.name)}</b> · ${nm("terms", a.term)}`) +
      select(
        "Carrera",
        "major",
        [
          ["", "Elige una carrera"],
          ...[...new Set(ts.map((t) => t.major))].map((m) => [m, m]),
        ],
        previous ? find("tasks", previous.task).major : "",
      ) +
      '<div id="taskPicker"></div>' +
      field(
        "Sección académica o grupo",
        "grp",
        previous?.grp || "",
        "text",
        'maxlength="80" placeholder="Ej. MA-301"',
      ) +
      two(
        numeric("Alumnos", "students", previous?.students || 1),
        numeric("Grupos de trabajo", "teams", previous?.teams || 1),
      ),
    (d) => {
      if (d.teams > d.students)
        return error("No puede haber más grupos que alumnos.");
      let items = {};
      if (previous)
        for (let l of S.loans.filter((l) => l.job === previous.id)) {
          let type = find("units", l.unit).type;
          items[type] = (items[type] || 0) + 1;
        }
      openCart(null, { ...d, term: a.term, site: a.site }, items);
    },
    "Elegir recursos",
  );
  let major = $("dialog [name=major]");
  function tasks() {
    $("#taskPicker").innerHTML = major.value
      ? select(
          "Tarea autorizada",
          "task",
          [
            ["", "Elige una tarea"],
            ...ts
              .filter((t) => t.major === major.value)
              .map((t) => [t.id, t.module + " · " + t.name]),
          ],
          previous?.task,
        )
      : "";
  }
  major.onchange = tasks;
  tasks();
}
function openCart(j, meta = {}, items = {}, keep = []) {
  close();
  let reserved = j?.status == "Reservada",
    pending = reserved ? unitsFor(j) : [];
  if (reserved) items = {};
  if (reserved) for (let u of pending) items[u.type] = (items[u.type] || 0) + 1;
  if (
    j?.status == "Borrador" &&
    !keep.length &&
    Object.keys(items).length === 0
  )
    for (let v of JSON.parse(j.cart)) items[v.type] = v.qty;
  cart = { j, meta, items, picked: keep, reserved, pending };
  screen = "Mis actividades";
  let title = reserved
    ? "Retirar reserva"
    : j?.status == "En curso"
      ? "Retiro adicional"
      : "Preparar solicitud";
  $("#view").innerHTML =
    heading(
      title,
      nm("tasks", j?.task || meta.task) +
        " · " +
        nm("sites", S.assignment.site) +
        " · " +
        h(j?.grp || meta.grp),
      btn(
        "Volver",
        () =>
          dialog(
            "Salir de la solicitud",
            tip(
              "Se perderán los cambios sin guardar. Los movimientos confirmados se conservan.",
            ),
            () => go("Mis actividades"),
            "Volver",
          ),
        "ArrowLeft",
      ),
    ) +
    `<div class="split"><div>${section(reserved ? "Unidades reservadas" : "Almacén central", `<div class="search">${icon("Search")}<input id="q" placeholder="Buscar herramienta o código, por ejemplo DEMO-A001" aria-label="Buscar herramienta o código"></div>` + tip(reserved ? "Marca los códigos que coincidan con las piezas recibidas. Reporta cualquier defecto antes de aceptar." : "Marca cada código escrito en las piezas. Para planear un grupo, también puedes indicar primero la cantidad que necesitas.") + '<div id="catalog"></div>')}</div><div id="basket"></div></div>`;
  const { picked } = cart;
  let byType = {};
  for (let u of reserved ? pending : S.units) (byType[u.type] ??= []).push(u);
  function mark(u) {
    let k = u.type,
      idx = picked.indexOf(u.id);
    if (idx >= 0) {
      picked.splice(idx, 1);
      if (
        !reserved &&
        items[k] ===
          picked.filter((i) => find("units", i).type === k).length + 1
      )
        items[k]--;
    } else {
      picked.push(u.id);
      items[k] = Math.max(
        items[k] || 0,
        picked.filter((i) => find("units", i).type === k).length,
      );
    }
    drawBasket();
    drawCatalog();
  }
  function clearActions(container) {
    for (let el of $$(container + " [data-act]"))
      delete functionsMap[el.dataset.act];
  }
  function drawCatalog() {
    clearActions("#catalog");
    let offsets = new Map(
      $$("#catalog .codes").map((el) => [el.dataset.type, el.scrollTop]),
    );

    let q = lower($("#q").value.trim());
    let types = S.types.filter((t) => byType[t.id]?.length);
    $("#catalog").innerHTML =
      types
        .map((t) => {
          let all = byType[t.id],
            shown = lower([t.name, t.model, t.place, t.kind]).includes(q)
              ? all
              : all.filter((u) => lower(u.code).includes(q));
          if (!shown.length) return "";
          let off = t.site && t.site !== S.assignment.site,
            n = all.filter(
              (u) => !u.restricted && u.status === "Disponible",
            ).length;
          let qty =
            reserved || off
              ? ""
              : `<div class="actions"><input aria-label="Cantidad de ${h(t.name)}" class="qty" type="number" min="1" max="1000" value="${items[t.id] || 1}">${btn(
                  "Fijar cantidad",
                  (b) => {
                    let el = b.previousElementSibling;
                    if (!el.reportValidity() || !el.value) return;
                    if (
                      +el.value <
                      all.filter((u) => picked.includes(u.id)).length
                    )
                      return toast(
                        "Desmarca primero las unidades sobrantes.",
                        true,
                      );
                    items[t.id] = +el.value;
                    drawBasket();
                    if (items[t.id] > n)
                      toast(
                        "Superas la disponibilidad. Puedes guardar un borrador.",
                        true,
                      );
                  },
                  "Plus",
                  "tiny",
                )}</div>`;
          let codes = shown
            .map((u) => {
              let disabled =
                  u.restricted ||
                  off ||
                  (!reserved && u.status != "Disponible"),
                sel = picked.includes(u.id);
              return `<button type="button" aria-label="${h(u.code)}" aria-pressed="${sel}" ${disabled ? "disabled" : act(() => mark(u))}>${icon(sel ? "Check" : "Tag", 15)}${h(u.code)}${disabled ? " · " + (u.restricted ? "Acceso limitado" : off ? "Otro puesto" : h(u.status)) : ""}</button>`;
            })
            .join("");
          return `<div class="codegroup"><div class="line">${text(desc(t), h(t.place) + " · " + (reserved ? all.length + " en reserva" : n + " disponibles"))}${qty}</div><div class="codes" data-type="${t.id}">${codes}</div></div>`;
        })
        .join("") || empty("No encontramos ese recurso o código.");
    for (let group of $$("#catalog .codes"))
      group.scrollTop = offsets.get(group.dataset.type) || 0;
  }
  function drawBasket() {
    clearActions("#basket");
    let lines = Object.entries(items).filter(([k, v]) => v > 0),
      total = sum(lines.map(([k, v]) => v));
    $("#basket").innerHTML = section(
      "Solicitud · " + total,
      (lines.length
        ? lines
            .map(([k, v]) => {
              let us = picked
                .map((i) => find("units", i))
                .filter((u) => u.type == k)
                .reverse();
              return `<div class="item"><div class="row">${text(nm("types", k), us.length + " de " + v + " identificadas")}${
                reserved
                  ? ""
                  : actions(
                      btn(
                        "Restar",
                        () => {
                          if (v > us.length) items[k]--;
                          else
                            return toast("Desmarca primero un código.", true);
                          drawBasket();
                        },
                        "Minus",
                        "icon",
                      ),
                      btn(
                        "Eliminar",
                        () => {
                          delete items[k];
                          for (let u of us)
                            picked.splice(picked.indexOf(u.id), 1);
                          drawBasket();
                          drawCatalog();
                        },
                        "Trash2",
                        "icon",
                      ),
                    )
              }</div>${us
                .map(
                  (u) =>
                    `<div class="line">${text(h(u.code), prior(u) + "<br>Actual · " + h(u.condition))}${actions(
                      btn(
                        "Reportar",
                        () => report(u, j),
                        "TriangleAlert",
                        "tiny",
                      ),
                      btn(
                        "Quitar",
                        () => {
                          picked.splice(picked.indexOf(u.id), 1);
                          drawBasket();
                          drawCatalog();
                        },
                        "X",
                        "icon",
                      ),
                    )}</div>`,
                )
                .join("")}</div>`;
            })
            .join("")
        : empty("Marca el código de una pieza para comenzar.", "Tag")) +
        `<p>${picked.length} de ${total} unidades marcadas</p><progress max="${total || 1}" value="${picked.length}"></progress>` +
        (total
          ? `<div class="stack">${btn("Revisar retiro", () => confirmCart("take"), "CheckCheck", "primary")}${!j || j.status == "Borrador" ? btn("Reservar", () => confirmCart("reserve"), "CalendarClock") + btn("Guardar borrador", () => confirmCart("draft"), "FileText") : ""}</div>`
          : ""),
    );
  }
  function confirmCart(op) {
    let lines = Object.entries(items)
        .filter(([k, v]) => v > 0)
        .map(([k, v]) => ({ type: +k, qty: v })),
      taking = op == "take";
    if (op != "draft" && picked.length !== sum(lines.map((l) => l.qty)))
      return toast(
        "Marca los códigos de todas las unidades solicitadas.",
        true,
      );
    let title = {
      take: "Confirmar retiro",
      reserve: "Confirmar reserva",
      draft: "Guardar borrador",
    }[op];
    dialog(
      title,
      table(
        ["Recurso", "Cantidad", "Códigos internos"],
        lines.map((l) => [
          nm("types", l.type),
          l.qty,
          op == "draft"
            ? "Sin apartar"
            : picked
                .map((i) => find("units", i))
                .filter((u) => u.type === l.type)
                .map((u) => h(u.code))
                .join(", "),
        ]),
      ) +
        (taking
          ? tip(
              "Recibes estas unidades en estado conforme. Si hay un problema, vuelve y repórtalo antes de aceptar.",
            ) +
            '<label class="check"><input required type="checkbox"> He revisado y recibo conforme.</label>'
          : tip(
              op == "draft"
                ? "Guarda solo los tipos y cantidades, sin apartar existencias."
                : "Aparta únicamente los códigos marcados durante " +
                    S.brand.minutes +
                    " minutos. Consulta los códigos en Reservas.",
            )),
      () =>
        cmd(op, {
          ...meta,
          job: j?.id,
          cart: lines,
          units: picked,
          accept: taking,
        }),
      title,
    );
  }
  if ($("#q")) $("#q").oninput = drawCatalog;
  drawCatalog();
  drawBasket();
  $("#q").focus();
}
function returnPage(j) {
  close();
  let items = unitsFor(j);
  let body =
    '<div class="search"><input type="search" id="findReturn" placeholder="Filtrar por código o herramienta"></div>' +
    tip(
      "Marca solo las unidades que tienes delante. Las demás seguirán en préstamo.",
    ) +
    actions(
      btn(
        "Marcar todas las visibles",
        () => {
          for (let u of items) {
            let b = $("#c" + u.id);
            if (!b.checked && !b.closest(".item").hidden) {
              b.checked = true;
              b.onchange();
            }
          }
          update();
        },
        "CheckCheck",
      ),
      btn(
        "Desmarcar",
        () => {
          for (let u of items) {
            let b = $("#c" + u.id);
            b.checked = false;
            b.onchange();
          }
          update();
        },
        "X",
      ),
    );
  body +=
    items
      .map(
        (u) =>
          `<div class="item"><div class="row"><label class="check"><input type="checkbox" id="c${u.id}">${label(u)}</label><select id="s${u.id}">${opts(["Óptimo", "Deteriorado", "Averiado", "Incompleto", "Extraviado"])}</select></div><div id="n${u.id}"></div></div>`,
      )
      .join("") +
    '<div id="counter"></div><label class="check"><input type="checkbox" name="during"> Falla detectada durante el uso</label>' +
    (admin ? protect("Motivo de recepción excepcional") : "");
  dialog(
    "Devolver · " + id(j.id),
    body,
    (d) => {
      let selected = items
        .filter((u) => $("#c" + u.id).checked)
        .map((u) => ({
          unit: u.id,
          condition: $("#s" + u.id).value,
          note: d["note" + u.id] || "",
        }));
      if (d.during && !selected.some((x) => x.condition != "Óptimo"))
        return error("Indica qué unidad presentó la falla y su condición.");
      if (!selected.length) return error("Selecciona al menos una unidad.");
      return cmd(admin ? "receive" : "return", {
        items: selected,
        job: j.id,
        during: !!d.during,
        reason: d.reason,
        password: d.password,
      });
    },
    "Confirmar devolución",
    true,
  );
  function update() {
    let picked = items.filter((u) => $("#c" + u.id).checked);
    $("#counter").innerHTML = tip(
      `${picked.length} seleccionadas · ${picked.filter((u) => $("#s" + u.id).value != "Óptimo").length} en revisión · ${items.length - picked.length} pendientes. La actividad se cierra por separado.`,
    );
  }
  for (let u of items) {
    $("#c" + u.id).onchange = () => {
      let selected = $("#c" + u.id).checked;
      $("#s" + u.id).disabled = !selected;
      let el = $("#n" + u.id + " textarea");
      if (el) el.required = selected;
      update();
    };
    $("#s" + u.id).onchange = (e) => {
      $("#c" + u.id).checked = true;
      $("#n" + u.id).innerHTML =
        e.target.value == "Óptimo"
          ? ""
          : area("Describe el problema", "note" + u.id);
      update();
    };
  }
  update();
  $("#findReturn").oninput = (e) => {
    for (let u of items)
      $("#c" + u.id).closest(".item").hidden = !lower(label(u)).includes(
        lower(e.target.value),
      );
  };
}
function instructorPage(view) {
  let a = S.assignment,
    open = S.jobs.filter(active),
    pending = open.filter((j) => unitsFor(j).length),
    reservations = S.jobs.filter((j) => j.status == "Reservada"),
    asks = S.cases.filter((t) => !t.closed && !t.answer);
  let welcome = heading(
    "Hola, " + first(S.me.name),
    a
      ? nm("terms", a.term) + " · " + nm("sites", a.site)
      : "Sin asignación vigente. Consulta al administrador.",
  );
  if (screen == "Nueva actividad") {
    view.innerHTML =
      welcome + btn("Elegir tarea", () => newJob(), "Plus", "primary");
    newJob();
    return;
  }
  if (screen == "Reportar problema") {
    view.innerHTML =
      heading(
        screen,
        "Antes de aceptar una unidad disponible o reservada por ti.",
      ) +
      section(
        "Identificar unidad",
        searchable(
          table(
            ["Código interno", "Recurso", "Estado", ""],
            S.units
              .filter(
                (u) =>
                  u.status == "Disponible" ||
                  (u.status == "Reservado" && u.job),
              )
              .map((u) => [
                h(u.code),
                nm("types", u.type),
                pill(u.status),
                btn(
                  "Reportar",
                  () => report(u, find("jobs", u.job)),
                  "TriangleAlert",
                  "tiny",
                ),
              ]),
          ),
          "Buscar código o recurso…",
        ) +
          tip(
            "Para fallas durante la práctica, entra en Devolver e indica la condición. Así se cierra el préstamo de esa unidad y queda en revisión.",
          ) +
          btn("Ir a devoluciones", () => go("Devolver"), "Undo2"),
      );
    return;
  }
  if (screen == "Inicio") {
    view.innerHTML =
      welcome +
      `<div class="hero"><div class="eyebrow">ALMACÉN CENTRAL</div><h2>¿Qué vas a hacer hoy?</h2>${actions(
        btn("Nueva actividad", () => newJob(), "Plus", "white"),
        btn("Devolver equipos", () => go("Devolver"), "Undo2", "ghost"),
      )}</div>` +
      `<div class="metrics">${metric("En curso y pendientes", open.length, "ClipboardList", () => go("Mis actividades", "open"))}${metric("Unidades en uso", sum(pending.map((j) => unitsFor(j).length)), "Wrench", () => go("Devolver"))}${metric("Reservas", reservations.length, "CalendarClock", () => go("Reservas"))}${metric("Borradores", count(S.jobs, "Borrador"), "FileText", () => go("Mis actividades", "Borrador"))}</div>` +
      asks
        .map((t) =>
          section(
            "Aclaración solicitada",
            text(label(find("units", t.unit)), h(t.request)) +
              btn(
                "Responder",
                () =>
                  dialog(
                    "Respuesta a administración",
                    tip(h(t.request)) + area("Tu explicación", "answer"),
                    (d) => cmd("answer", { ...d, ticket: t.id }),
                  ),
                "Pencil",
              ),
          ),
        )
        .join("") +
      section(
        "Trabajo pendiente",
        jobTable(
          S.jobs.filter(
            (j) => active(j) || ["Reservada", "Borrador"].includes(j.status),
          ),
        ),
        btn("Ver todo", () => go("Mis actividades"), "ArrowRight", "tiny"),
      );
    return;
  }
  let list =
    screen == "Reservas"
      ? reservations
      : screen == "Devolver"
        ? pending
        : filter == "open"
          ? open
          : filter
            ? S.jobs.filter((j) => j.status == filter)
            : S.jobs;
  view.innerHTML =
    heading(
      screen,
      screen == "Devolver"
        ? "Elige una actividad. Puedes devolver por partes y cerrar la práctica después."
        : "Consulta tus registros personales.",
      filter ? btn("Ver todas", () => go(screen)) : "",
    ) +
    section(
      screen == "Mi historial" ? "Movimientos" : "Actividades",
      screen == "Mi historial"
        ? history(S.events)
        : searchable(jobTable(list, screen == "Devolver" ? "return" : "")),
    );
}
