// JS mínimo: marca hasta dos fichas y, al elegir la segunda, navega a
// <url base>/<a>/<b>. No calcula nada -- el cara a cara lo arma el
// backend. Tocar una ficha ya elegida la desmarca (por si te equivocaste).
// Si las fichas traen data-rivales, se apagan las que darían un cara a cara
// vacío.
(function () {
  const grid = document.getElementById("enfrentamiento-grid");
  const estado = document.getElementById("selector-estado");
  if (!grid) return;

  const urlBase = grid.dataset.urlBase;
  const fichas = Array.from(grid.querySelectorAll(".jugador-tile-boton"));
  let primera = null;

  function actualizarEstado() {
    if (!estado) return;
    estado.textContent = primera
      ? `${primera.dataset.nombreVisible} vs... elegí el rival.`
      : `Elegí el primer ${grid.dataset.que}.`;
  }

  // Sin nadie elegido se apagan los que nunca se cruzaron con nadie; con
  // uno elegido, los que nunca se cruzaron con él.
  function actualizarDisponibles() {
    const rivales = primera?.dataset.rivales?.split(",");
    fichas.forEach((ficha) => {
      if (ficha.dataset.rivales === undefined || ficha === primera) return;
      ficha.disabled = rivales ? !rivales.includes(ficha.dataset.id) : ficha.dataset.rivales === "";
    });
  }

  function marcar(ficha, seleccionada) {
    ficha.classList.toggle("jugador-tile-seleccionado", seleccionada);
    ficha.setAttribute("aria-pressed", seleccionada ? "true" : "false");
  }

  fichas.forEach((ficha) => {
    ficha.addEventListener("click", () => {
      if (primera === ficha) {
        marcar(ficha, false);
        primera = null;
        actualizarEstado();
        actualizarDisponibles();
        return;
      }
      if (!primera) {
        primera = ficha;
        marcar(ficha, true);
        actualizarEstado();
        actualizarDisponibles();
        return;
      }
      marcar(ficha, true);
      window.location.href = `${urlBase}/${primera.dataset.id}/${ficha.dataset.id}`;
    });
  });

  actualizarDisponibles();

  // Al volver con el botón "atrás" del navegador, la página puede salir
  // del cache con las dos fichas todavía marcadas: se limpia todo.
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    grid.querySelectorAll(".jugador-tile-seleccionado").forEach((f) => marcar(f, false));
    primera = null;
    actualizarEstado();
    actualizarDisponibles();
  });
})();
