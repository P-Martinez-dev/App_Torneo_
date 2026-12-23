from functools import wraps
from flask import session, redirect, url_for, request, flash


def es_admin():
    return session.get("admin_usuario") is not None


def es_destino_interno(destino):
    """True si 'destino' es una ruta de esta misma app ("/torneos/3").

    El login vuelve a la página que venía en ?siguiente=, y ese valor lo
    puede escribir cualquiera en un link. Sin este chequeo, un link al
    login real podía terminar en un sitio ajeno que lo imite.

    No alcanza con pedir que empiece con "/": el navegador toma "//otro.com"
    como otro sitio, trata "\\" igual que "/", y descarta los tabs y saltos
    de línea ("/<tab>/otro.com" le queda "//otro.com")."""
    if not destino or not destino.startswith("/") or destino.startswith("//"):
        return False
    return "\\" not in destino and destino.isprintable()


def requiere_admin(vista):
    """Decorador para cualquier ruta que cree/edite/borre/suba algo.
    Si no hay sesión de admin, redirige al login en vez de ejecutar la
    vista -- esto es lo que oculta los botones de editar Y lo que
    bloquea el acceso directo por URL si alguien la escribe a mano."""
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not es_admin():
            flash("Tenés que iniciar sesión como admin para hacer eso.")
            return redirect(url_for("admin.login", siguiente=request.path))
        return vista(*args, **kwargs)
    return envoltura
