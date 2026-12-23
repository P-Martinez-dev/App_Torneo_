// Wrapped de La historia: muestra las placas de a una, a pantalla completa.
// Se avanza tocando la pantalla (el tercio izquierdo vuelve), deslizando,
// con las flechas del teclado o con los botones de abajo. No avanza solo a
// propósito: hay placas para leer, y cada uno va a su ritmo.
// Sin JS las placas se ven todas, una debajo de la otra.
(function () {
  const wrapped = document.getElementById("wrapped");
  if (!wrapped) return;

  const contenedor = document.getElementById("wrapped-placas");
  const placas = Array.from(contenedor.querySelectorAll(".placa"));
  const progreso = document.getElementById("wrapped-progreso");
  const contador = document.getElementById("wrapped-contador");
  const botonAnterior = document.getElementById("wrapped-anterior");
  const botonSiguiente = document.getElementById("wrapped-siguiente");
  const MIN_DESLIZAMIENTO = 50; // px
  let actual = 0;

  const tramos = placas.map(() => {
    const tramo = document.createElement("span");
    progreso.appendChild(tramo);
    return tramo;
  });

  function mostrar(indice) {
    if (indice < 0 || indice >= placas.length) return;
    actual = indice;
    placas.forEach((placa, i) => placa.classList.toggle("placa-activa", i === indice));
    tramos.forEach((tramo, i) => tramo.classList.toggle("wrapped-tramo-visto", i <= indice));
    contador.textContent = `${indice + 1} / ${placas.length}`;
    botonAnterior.disabled = indice === 0;
    botonSiguiente.disabled = indice === placas.length - 1;
    placas[indice].scrollTop = 0;
  }

  botonAnterior.addEventListener("click", () => mostrar(actual - 1));
  botonSiguiente.addEventListener("click", () => mostrar(actual + 1));

  contenedor.addEventListener("click", (e) => {
    // Los links de la última placa tienen que funcionar como links.
    if (e.target.closest("a, button")) return;
    const { left, width } = contenedor.getBoundingClientRect();
    mostrar(e.clientX - left < width / 3 ? actual - 1 : actual + 1);
  });

  let inicio = null;
  contenedor.addEventListener("touchstart", (e) => {
    inicio = e.touches.length === 1 ? e.touches[0] : null;
  }, { passive: true });
  contenedor.addEventListener("touchend", (e) => {
    if (!inicio) return;
    const dx = e.changedTouches[0].clientX - inicio.clientX;
    const dy = e.changedTouches[0].clientY - inicio.clientY;
    inicio = null;
    // Más horizontal que vertical: si no, es un scroll dentro de la placa.
    if (Math.abs(dx) < MIN_DESLIZAMIENTO || Math.abs(dx) < Math.abs(dy)) return;
    mostrar(dx < 0 ? actual + 1 : actual - 1);
  }, { passive: true });

  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") mostrar(actual + 1);
    else if (e.key === "ArrowLeft") mostrar(actual - 1);
    else if (e.key === "Escape") window.location.href = wrapped.dataset.urlCierre;
  });

  // La página de atrás no tiene que deslizarse mientras está abierto.
  document.body.style.overflow = "hidden";
  mostrar(0);
})();
