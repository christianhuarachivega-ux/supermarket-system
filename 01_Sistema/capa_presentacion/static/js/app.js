// SuperMarket System — comportamiento común de todas las pantallas
(function () {
  "use strict";
  const CLAVE_TECNICO = "supermarket.detallesTecnicos";

  // ---------------------------------------------------------------- «Ver detalles técnicos» (nombres UML)
  function aplicarModoTecnico(activo) {
    document.documentElement.classList.toggle("modo-tecnico", activo);
    document.querySelectorAll(".js-tecnico").forEach((c) => { c.checked = activo; });
  }
  function leerModoTecnico() {
    try { return localStorage.getItem(CLAVE_TECNICO) === "1"; } catch (e) { return false; }
  }

  // ---------------------------------------------------------------- confirmación antes de acciones que no se deshacen
  let modalConfirmar = null, alAceptar = null;
  window.confirmar = function (mensaje, textoBoton) {
    return new Promise((resolver) => {
      const el = document.getElementById("modalConfirmar");
      if (!el || !window.bootstrap) { resolver(window.confirm(mensaje)); return; }
      el.querySelector(".js-mensaje").textContent = mensaje;
      el.querySelector(".js-aceptar").textContent = textoBoton || "Sí, continuar";
      modalConfirmar = modalConfirmar || new bootstrap.Modal(el);
      let aceptado = false;
      alAceptar = () => {
        if (aceptado) return;
        aceptado = true;
        resolver(true);                                   // se responde al instante, aunque la ventana siga animándose
        modalConfirmar.hide();
        setTimeout(() => modalConfirmar.hide(), 400);     // por si se pulsó mientras la ventana aún se abría
      };
      el.addEventListener("hidden.bs.modal", () => resolver(aceptado), { once: true });
      modalConfirmar.show();
    });
  };

  // ---------------------------------------------------------------- tablas con búsqueda y paginación
  function prepararTabla(tabla) {
    const porPagina = parseInt(tabla.dataset.porPagina || "10", 10);
    const cuerpo = tabla.tBodies[0];
    const filas = Array.from(cuerpo.rows).filter((f) => !f.classList.contains("sin-datos"));
    if (!filas.length) return;
    const contenedor = tabla.closest(".table-responsive") || tabla;
    let texto = "", pagina = 1;

    let entrada = null;
    if (tabla.dataset.buscar !== undefined) {
      const herramientas = document.createElement("div");
      herramientas.className = "tabla-herramientas";
      herramientas.innerHTML = '<div class="input-group buscar"><span class="input-group-text"><i class="bi bi-search"></i></span>' +
        '<input class="form-control" type="search"></div>';
      entrada = herramientas.querySelector("input");
      entrada.placeholder = tabla.dataset.buscar || "Buscar…";
      contenedor.parentNode.insertBefore(herramientas, contenedor);
      entrada.addEventListener("input", () => { texto = entrada.value.trim().toLowerCase(); pagina = 1; dibujar(); });
    }
    const pie = document.createElement("div");
    pie.className = "paginacion";
    contenedor.parentNode.insertBefore(pie, contenedor.nextSibling);
    let vacio = null;

    function dibujar() {
      const visibles = filas.filter((f) => !texto || f.textContent.toLowerCase().includes(texto));
      const paginas = Math.max(1, Math.ceil(visibles.length / porPagina));
      pagina = Math.min(pagina, paginas);
      filas.forEach((f) => { f.style.display = "none"; });
      visibles.slice((pagina - 1) * porPagina, pagina * porPagina).forEach((f) => { f.style.display = ""; });
      if (!vacio) {
        vacio = cuerpo.insertRow(); vacio.className = "sin-datos";
        const celda = vacio.insertCell(); celda.colSpan = 99; celda.className = "text-secondary text-center py-4";
        celda.textContent = "No hay resultados para esa búsqueda.";
      }
      vacio.style.display = visibles.length ? "none" : "";
      if (visibles.length <= porPagina) { pie.innerHTML = visibles.length ? `<span>${visibles.length} registro(s)</span>` : ""; return; }
      const desde = (pagina - 1) * porPagina + 1, hasta = Math.min(pagina * porPagina, visibles.length);
      pie.innerHTML = `<span>Mostrando ${desde}–${hasta} de ${visibles.length}</span>
        <div class="btn-group"><button type="button" class="btn btn-claro btn-sm" data-ir="-1" ${pagina === 1 ? "disabled" : ""}>
        <i class="bi bi-chevron-left"></i> Anterior</button><button type="button" class="btn btn-claro btn-sm" disabled>${pagina} / ${paginas}</button>
        <button type="button" class="btn btn-claro btn-sm" data-ir="1" ${pagina === paginas ? "disabled" : ""}>Siguiente <i class="bi bi-chevron-right"></i></button></div>`;
      pie.querySelectorAll("[data-ir]").forEach((b) => b.addEventListener("click", () => { pagina += parseInt(b.dataset.ir, 10); dibujar(); }));
    }
    dibujar();
  }

  document.addEventListener("DOMContentLoaded", () => {
    aplicarModoTecnico(leerModoTecnico());
    document.querySelectorAll(".js-tecnico").forEach((c) => c.addEventListener("change", () => {
      try { localStorage.setItem(CLAVE_TECNICO, c.checked ? "1" : "0"); } catch (e) { /* navegador sin almacenamiento */ }
      aplicarModoTecnico(c.checked);
    }));

    const aceptar = document.querySelector("#modalConfirmar .js-aceptar");
    if (aceptar) aceptar.addEventListener("click", () => alAceptar && alAceptar());

    // formularios que piden confirmación: <form data-confirmar="¿…?">
    document.querySelectorAll("form[data-confirmar]").forEach((f) => f.addEventListener("submit", async (ev) => {
      if (f.dataset.confirmado === "1") return;
      ev.preventDefault();
      if (await window.confirmar(f.dataset.confirmar, f.dataset.botonConfirmar)) { f.dataset.confirmado = "1"; f.requestSubmit ? f.requestSubmit() : f.submit(); }
    }));

    // filtros que se aplican solos al cambiar
    document.querySelectorAll("[data-auto-enviar]").forEach((c) => c.addEventListener("change", () => c.form.submit()));

    document.querySelectorAll("table[data-paginar]").forEach(prepararTabla);

    // pestañas: abrir la indicada en la dirección (#proveedores) y recordarla al cambiar
    const abrirPestanaDeLaDireccion = () => {
      const pestana = location.hash && document.querySelector(`[data-bs-target="${location.hash}"]`);
      if (pestana && window.bootstrap) bootstrap.Tab.getOrCreateInstance(pestana).show();
    };
    abrirPestanaDeLaDireccion();
    window.addEventListener("hashchange", abrirPestanaDeLaDireccion);
    document.querySelectorAll(".nav-pestanas [data-bs-toggle=tab]").forEach((b) =>
      b.addEventListener("shown.bs.tab", () => history.replaceState(null, "", b.dataset.bsTarget)));

    // formulario que dio error: se vuelve a abrir su ventana con lo que ya se había escrito
    document.querySelectorAll(".modal[data-reabrir]").forEach((m) => bootstrap.Modal.getOrCreateInstance(m).show());
    document.querySelectorAll("[data-reabrir-click]").forEach((b) => b.click());

    // al abrir una ventana, el cursor va al primer campo
    document.querySelectorAll(".modal").forEach((m) => m.addEventListener("shown.bs.modal", () => {
      const campo = m.querySelector("input:not([type=hidden]):not([readonly]), select, textarea");
      if (campo) campo.focus();
    }));
  });
})();
