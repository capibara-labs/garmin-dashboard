/* Group page: the sheet that opens when leaving. It offers to add the group mates who are not friends yet (POST /api/amigos/<id>/pedir | aceptar)
   and always lets the person leave: leaving never depends on it. Python decides who is offered (the hidden `.salir-persona` marks) and the texts. */
(function () {
  "use strict";
  var form = document.getElementById("salir-form");
  if (!form) return;
  var T = form.dataset;
  var personas = Array.prototype.slice.call(form.querySelectorAll(".salir-persona"));

  function boton(texto, clase, alPulsar) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = clase;
    b.textContent = texto;
    b.addEventListener("click", alPulsar);
    return b;
  }

  function fila(marca, estado) {
    var li = document.createElement("li");
    li.className = "salir-fila";
    var quien = document.createElement("span");
    quien.className = "salir-quien";
    var nombre = document.createElement("b");
    nombre.textContent = marca.dataset.nombre;
    var usuario = document.createElement("small");
    usuario.textContent = marca.dataset.usuario ? "@" + marca.dataset.usuario : "";
    quien.append(nombre, usuario);
    var accion = document.createElement("span");
    accion.className = "salir-accion";
    var relacion = marca.dataset.rel;
    if (relacion === "enviada") {
      var enviada = boton(T.enviada, "boton sec chico", function () {});
      enviada.disabled = true;
      accion.append(enviada);
    } else {
      var verbo = relacion === "pidio" ? "aceptar" : "pedir";
      var b = boton(relacion === "pidio" ? T.aceptar : T.agregar, "boton chico", async function () {
        b.disabled = true;
        estado.textContent = "";
        try {
          var r = await fetch("/api/amigos/" + marca.dataset.id + "/" + verbo, { method: "POST", credentials: "same-origin",
            body: new URLSearchParams({ csrf: T.csrf }) });
          if (r.ok) {
            b.textContent = verbo === "aceptar" ? "✓" : T.enviada;
            b.className = "boton sec chico";
            return;
          }
        } catch (e) { /* the message below */ }
        estado.textContent = T.error;
        b.disabled = false;
      });
      accion.append(b);
    }
    li.append(quien, accion);
    return li;
  }

  var estado = document.createElement("p");
  estado.className = "salir-estado";
  estado.setAttribute("role", "status");

  function abrir() {
    var dialogo = document.createElement("dialog");
    dialogo.className = "dialogo salir-hoja";
    dialogo.setAttribute("aria-labelledby", "salir-t");
    var titulo = document.createElement("h3");
    titulo.id = "salir-t";
    titulo.className = "dl-t";
    titulo.textContent = T.titulo;
    var texto = document.createElement("p");
    // the plain confirmation starts with the same question the title already asks
    texto.textContent = form.dataset.confirmar.replace(T.titulo, "").trim();
    var pregunta = document.createElement("p");
    pregunta.textContent = T.pregunta;
    var lista = document.createElement("ul");
    lista.className = "salir-lista";
    personas.forEach(function (m) { lista.append(fila(m)); });
    var acciones = document.createElement("div");
    acciones.className = "acciones";
    acciones.append(
      boton(T.salir, "boton peligro", function () { dialogo.close(); form.dataset.confirmado = "1"; form.requestSubmit(); }),
      boton(T.quedarme, "boton sec", function () { dialogo.close(); })
    );
    dialogo.append(titulo, texto, pregunta, lista, estado, acciones);
    dialogo.addEventListener("click", function (e) { if (e.target === dialogo) dialogo.close(); });
    dialogo.addEventListener("close", function () { dialogo.remove(); });
    document.body.appendChild(dialogo);
    dialogo.showModal();
  }

  // Runs before the plain confirmation (confirmar.js, loaded after this one): this sheet is the confirmation.
  form.addEventListener("submit", function (e) {
    if (form.dataset.confirmado) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    abrir();
  });
})();
