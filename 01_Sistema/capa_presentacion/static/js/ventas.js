// Registrar ventas «include» Registrar pago — Interfaz de Usuario (punto de venta)
const $ = (id) => document.getElementById(id);
const bs = (n) => "Bs " + Number(n || 0).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
// Escapa el texto antes de insertarlo en la página (evita que un nombre con código HTML se ejecute)
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const CSRF = document.querySelector('meta[name="csrf-token"]').content;
let catalogo = [], carrito = [], categoria = "", clientes = [];

async function api(url, opciones = {}) {
  const r = await fetch(url, { headers: { "Content-Type": "application/json", "X-CSRF-Token": CSRF }, ...opciones });
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(datos.error || "No se pudo comunicar con el servidor.");
  return datos;
}

async function cargarCatalogo() {
  const q = new URLSearchParams({ busqueda: $("busqueda").value, categoria });
  catalogo = await api("/api/catalogo?" + q);
  $("catalogo").innerHTML = catalogo.map((p) => `
    <button type="button" class="producto ${p.cantidadActual <= 0 ? "agotado" : ""}" data-id="${p.idProducto}" ${p.cantidadActual <= 0 ? "disabled" : ""}>
      <span class="cat">${esc(p.categoria)}</span>
      <span class="nom">${esc(p.nombre)}</span>
      <span class="pie-prod"><span class="precio">${bs(p.precioVenta)}</span>
        <span class="stock ${p.stockSuficiente ? "" : "bajo"}">${p.cantidadActual <= 0 ? "Agotado" : p.cantidadActual + " u."}</span></span>
    </button>`).join("") || `<div class="tarjeta text-secondary">No se encontraron productos.</div>`;
  document.querySelectorAll(".producto:not(.agotado)").forEach((el) =>
    el.addEventListener("click", () => agregar(catalogo.find((p) => p.idProducto == el.dataset.id))));
}

function agregar(p) {
  const it = carrito.find((i) => i.idProducto === p.idProducto);
  const actual = it ? it.cantidad : 0;
  if (actual + 1 > p.cantidadActual) return mostrarError(`Solo hay ${p.cantidadActual} unidades de «${p.nombre}».`);
  it ? it.cantidad++ : carrito.push({ idProducto: p.idProducto, nombre: p.nombre, precio: p.precioVenta, stock: p.cantidadActual, cantidad: 1 });
  dibujar();
}

function cambiar(id, delta) {
  const it = carrito.find((i) => i.idProducto === id);
  if (!it) return;
  if (delta > 0 && it.cantidad + 1 > it.stock) return mostrarError(`Solo hay ${it.stock} unidades de «${it.nombre}».`);
  it.cantidad += delta;
  carrito = carrito.filter((i) => i.cantidad > 0);
  dibujar();
}

const total = () => carrito.reduce((s, i) => s + Math.round(i.precio * i.cantidad * 100) / 100, 0);
const metodo = () => document.querySelector("input[name=metodo]:checked").value;

function dibujar() {
  ocultarError();
  $("items").innerHTML = carrito.length ? carrito.map((i) => `
    <div class="linea">
      <div class="flex-grow-1"><div class="nom">${esc(i.nombre)}</div><div class="det">${bs(i.precio)} × ${i.cantidad} = <b>${bs(i.precio * i.cantidad)}</b></div></div>
      <div class="cantidad"><button type="button" onclick="cambiar(${i.idProducto},-1)" aria-label="Quitar uno">−</button>
        <span>${i.cantidad}</span><button type="button" onclick="cambiar(${i.idProducto},1)" aria-label="Agregar uno">+</button></div>
    </div>`).join("") : `<div class="text-secondary text-center py-4"><i class="bi bi-basket2 fs-2 d-block mb-1"></i>Toque un producto o lea su código de barras.</div>`;
  $("total").textContent = bs(total());
  // barra del celular: cuántos productos y cuánto hay que cobrar
  const unidades = carrito.reduce((s, i) => s + i.cantidad, 0);
  $("barraCantidad").textContent = unidades === 1 ? "1 producto" : `${unidades} productos`;
  $("barraTotal").textContent = bs(total());
  actualizarBarraCobro();
  calcularCambio();
}

// la barra se muestra solo si hay productos y la «Venta actual» no está a la vista
let ventaActualVisible = false;
function actualizarBarraCobro() {
  $("barraCobro").classList.toggle("d-none", !carrito.length || ventaActualVisible);
}
if ("IntersectionObserver" in window) {
  new IntersectionObserver((entradas) => {
    ventaActualVisible = entradas[0].isIntersecting;
    actualizarBarraCobro();
  }, { threshold: 0.15 }).observe($("ventaActual"));
}

function calcularCambio() {
  const monto = parseFloat($("monto").value || 0), t = total();
  const alcanza = monto >= t && t > 0;
  $("cajaCambio").classList.toggle("falta", !alcanza);
  $("textoCambio").textContent = alcanza ? "Cambio" : (t > 0 ? "Falta" : "Cambio");
  $("cambio").textContent = alcanza ? bs(monto - t) : (t > 0 ? bs(t - monto) : bs(0));
  $("registrar").disabled = !carrito.length || !alcanza;
}

function mostrarError(msg) { $("errorVenta").textContent = msg; $("errorVenta").classList.remove("d-none"); }
function ocultarError() { $("errorVenta").classList.add("d-none"); }

async function registrar() {
  if ($("registrar").disabled) return;
  $("registrar").disabled = true;
  try {
    const r = await api("/api/ventas", { method: "POST", body: JSON.stringify({
      idCliente: $("cliente").value || null, metodoPago: metodo(), montoPago: parseFloat($("monto").value || 0),
      items: carrito.map((i) => ({ idProducto: i.idProducto, cantidad: i.cantidad })) }) });
    window.location = URL_TICKET + r.idVenta;
  } catch (e) { mostrarError(e.message); await cargarCatalogo(); calcularCambio(); }
}

async function vaciar() {
  if (carrito.length && !(await window.confirmar("Se quitarán todos los productos de la venta actual.", "Sí, vaciar"))) return;
  carrito = []; $("monto").value = ""; dibujar(); $("codigo").focus();
}

async function cargarClientes(seleccionar) {
  clientes = await api("/api/clientes");
  $("cliente").innerHTML = `<option value="">Sin cliente</option>` +
    clientes.map((c) => `<option value="${c.idCliente}">${esc(c.nombre)}${c.telefono ? " · " + esc(c.telefono) : ""}</option>`).join("");
  if (seleccionar) $("cliente").value = seleccionar;
  $("btnEditarCliente").disabled = !$("cliente").value;
}

function abrirCliente(c) {
  $("tituloCliente").textContent = c ? "Actualizar datos del cliente" : "Registrar cliente";
  $("cliId").value = c ? c.idCliente : ""; $("cliNombre").value = c ? c.nombre : "";
  $("cliTelefono").value = c ? c.telefono : ""; $("cliCorreo").value = c ? c.correo : "";
  $("errorCliente").classList.add("d-none");
}

async function guardarCliente() {
  const id = $("cliId").value, cuerpo = JSON.stringify({ nombre: $("cliNombre").value, telefono: $("cliTelefono").value, correo: $("cliCorreo").value });
  try {
    const c = await api(id ? `/api/clientes/${id}` : "/api/clientes", { method: id ? "PUT" : "POST", body: cuerpo });
    await cargarClientes(c.idCliente);
    bootstrap.Modal.getInstance($("modalCliente")).hide();
  } catch (e) { $("errorCliente").textContent = e.message; $("errorCliente").classList.remove("d-none"); }
}

document.addEventListener("DOMContentLoaded", () => {
  cargarCatalogo(); cargarClientes(); dibujar();
  $("codigo").focus();
  let espera; $("busqueda").addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(cargarCatalogo, 250); });
  $("codigo").addEventListener("keydown", async (ev) => {
    if (ev.key !== "Enter" || !$("codigo").value.trim()) return;
    try { agregar(await api("/api/producto/" + encodeURIComponent($("codigo").value.trim()))); $("codigo").value = ""; }
    catch (e) { mostrarError(e.message); $("codigo").select(); }
  });
  document.querySelectorAll("#categorias .chip-cat").forEach((b) => b.addEventListener("click", () => {
    document.querySelectorAll("#categorias .chip-cat").forEach((x) => x.classList.remove("activo"));
    b.classList.add("activo"); categoria = b.dataset.cat; cargarCatalogo();
  }));
  // botones rápidos de monto: solo llenan el campo «monto» del Pago
  document.querySelectorAll("[data-monto]").forEach((b) => b.addEventListener("click", () => {
    $("monto").value = b.dataset.monto === "exacto" ? total().toFixed(2) : b.dataset.monto;
    calcularCambio(); $("monto").focus();
  }));
  $("monto").addEventListener("input", calcularCambio);
  $("monto").addEventListener("keydown", (ev) => { if (ev.key === "Enter") { ev.preventDefault(); registrar(); } });
  $("registrar").addEventListener("click", registrar);
  $("irACobrar").addEventListener("click", () => {
    $("ventaActual").scrollIntoView({ behavior: "smooth", block: "start" });
    setTimeout(() => $("monto").focus({ preventScroll: true }), 450);
  });
  $("vaciar").addEventListener("click", vaciar);
  document.addEventListener("keydown", (ev) => {
    if (document.querySelector(".modal.show")) return;
    if (ev.key === "Escape") { ev.preventDefault(); vaciar(); }
    if (ev.key === "F2") { ev.preventDefault(); $("codigo").focus(); }
  });
  $("cliente").addEventListener("change", () => $("btnEditarCliente").disabled = !$("cliente").value);
  $("btnNuevoCliente").addEventListener("click", () => abrirCliente(null));
  $("btnEditarCliente").addEventListener("click", () => {
    abrirCliente(clientes.find((c) => c.idCliente == $("cliente").value));
    new bootstrap.Modal($("modalCliente")).show();
  });
  $("guardarCliente").addEventListener("click", guardarCliente);
});
