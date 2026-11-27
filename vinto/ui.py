"""Adaptador de entrada: interfaz NiceGUI (RF-01..10)."""
from datetime import datetime
from nicegui import app, ui
from .domain import Categoria, DominioError, Estado, Rol, Usuario

CENTRO = (-17.384, -66.313)
ERRORES = (DominioError, ValueError, TypeError)


def _fecha(v, fin=False):
    return datetime.fromisoformat(v + ("T23:59:59" if fin else "T00:00:00")) if v else None


def registrar_paginas(c):
    @ui.page("/login")
    def login():
        ui.colors(primary="#2e7d32")
        with ui.card().classes("absolute-center w-80"):
            ui.label("Incidentes Ambientales – Vinto").classes("text-lg")
            u = ui.input("Usuario").classes("w-full")
            p = ui.input("Contraseña", password=True, password_toggle_button=True).classes("w-full")

            def entrar():
                usr = c.autenticar.ejecutar(u.value, p.value)
                if usr:
                    app.storage.user["usuario"] = {"nombre": usr.nombre, "rol": usr.rol.value}
                    ui.navigate.to("/")
                else:
                    ui.notify("Credenciales inválidas", type="negative")
            p.on("keydown.enter", entrar)
            ui.button("Ingresar", on_click=entrar).classes("w-full")

    @ui.page("/")
    def inicio():
        ui.colors(primary="#2e7d32")
        s = app.storage.user.get("usuario")
        if not s:
            ui.navigate.to("/login")
            return
        usuario = Usuario(s["nombre"], Rol(s["rol"]))
        staff = usuario.rol in (Rol.FUNCIONARIO, Rol.ADMIN)
        admin = usuario.rol is Rol.ADMIN

        with ui.header().classes("items-center justify-between"):
            ui.label("Reporte de Incidentes Medio Ambientales – Vinto").classes("text-lg")
            with ui.row().classes("items-center"):
                ui.label(f"{usuario.nombre} ({usuario.rol.value})")
                ui.button("Salir", on_click=lambda: (app.storage.user.clear(), ui.navigate.to("/login"))).props("flat color=white")

        def formulario():  # RF-01, 02, 03, 04
            est = {"foto": None}
            cat = ui.select([x.value for x in Categoria], label="Categoría", value=Categoria.BASURA.value).classes("w-full")
            desc = ui.textarea("Descripción").classes("w-full")
            ref = ui.input("Referencias del lugar").classes("w-full")
            fecha = ui.input("Fecha y hora", value=datetime.now().strftime("%Y-%m-%dT%H:%M")).props("type=datetime-local")
            ui.label("Haga clic en el mapa para marcar la ubicación")
            m = ui.leaflet(center=CENTRO, zoom=14).classes("w-full h-80")
            marcador = m.marker(latlng=CENTRO)
            with ui.row():
                lat = ui.number("Latitud", value=CENTRO[0], format="%.6f")
                lon = ui.number("Longitud", value=CENTRO[1], format="%.6f")

            def click(e):
                la, lo = e.args["latlng"]["lat"], e.args["latlng"]["lng"]
                marcador.move(la, lo)
                lat.value, lon.value = la, lo
            m.on("map-click", click)

            def subir(e):
                est["foto"] = (e.name, e.content.read())
                ui.notify("Foto cargada")
            ui.upload(label="Foto de evidencia", auto_upload=True, max_files=1, on_upload=subir).props("accept=image/*")

            def enviar():
                try:
                    c.registrar.ejecutar(usuario, cat.value, desc.value, lat.value, lon.value, ref.value,
                                         datetime.fromisoformat(fecha.value), *(est["foto"] or (None, None)))
                    ui.notify("Incidente registrado", type="positive")
                    desc.value = ref.value = ""
                except ERRORES as ex:
                    ui.notify(str(ex), type="negative")
            ui.button("Enviar reporte", on_click=enviar)

        @ui.refreshable
        def lista():  # RF-05, 06, 07
            items = c.consultar.listar(categoria=cat_f.value, estado=est_f.value, zona=zona_f.value,
                                       desde=_fecha(d_f.value), hasta=_fecha(h_f.value, True))
            filas = [{"id": i.id, "fecha": i.fecha.strftime("%Y-%m-%d %H:%M"), "categoria": i.categoria.value,
                      "zona": i.zona, "estado": i.estado.value, "responsable": i.responsable or "—"} for i in items]
            cols = [{"name": k, "label": k.capitalize(), "field": k, "align": "left"} for k in
                    ("id", "fecha", "categoria", "zona", "estado", "responsable")]
            panel = ui.column().classes("w-full")

            def mostrar(_=None):
                panel.clear()
                with panel:
                    if not tabla.selected:
                        return
                    inc = c.consultar.obtener(tabla.selected[0]["id"])
                    ui.label(f"#{inc.id} · {inc.categoria.value} · {inc.estado.value}").classes("text-lg")
                    ui.label(inc.descripcion)
                    ui.label(f"Ref: {inc.referencia or '—'} | Reportó: {inc.reportante} | "
                             f"({inc.coordenadas.lat:.5f}, {inc.coordenadas.lon:.5f})")
                    if inc.foto:
                        ui.image(f"/uploads/{inc.foto}").classes("w-64")
                    if not staff:
                        return

                    def ejecutar(fn, *a):
                        try:
                            fn(usuario, inc.id, *a)
                            ui.notify("Actualizado", type="positive")
                            lista.refresh()
                        except ERRORES as ex:
                            ui.notify(str(ex), type="negative")
                    if inc.estado is Estado.ATENDIDO and not admin:
                        ui.label("Solo el administrador puede cerrar el incidente")
                    elif inc.estado is not Estado.CERRADO:
                        ui.button("Avanzar estado", on_click=lambda: ejecutar(c.cambiar_estado.ejecutar))
                    if admin:
                        resp = ui.select(c.usuarios.responsables(), label="Responsable", value=inc.responsable).classes("w-64")
                        ui.button("Asignar responsable", on_click=lambda: ejecutar(c.asignar.ejecutar, resp.value))

            tabla = ui.table(columns=cols, rows=filas, row_key="id", selection="single",
                             on_select=mostrar).classes("w-full")

        @ui.refreshable
        def mapa():  # RF-08
            items = c.consultar.listar()
            m = ui.leaflet(center=CENTRO, zoom=13).classes("w-full h-96")
            for i in items:
                m.marker(latlng=(i.coordenadas.lat, i.coordenadas.lon))
            ui.label(f"{len(items)} incidentes marcados")

        @ui.refreshable
        def panel_stats():  # RF-09
            e = c.estadisticas.ejecutar(usuario)
            with ui.row():
                for t, v in (("Total de incidentes", e["total"]), ("Tiempo medio de respuesta", f"{e['horas']:.1f} h")):
                    with ui.card():
                        ui.label(t)
                        ui.label(str(v)).classes("text-2xl")
            ui.echart({"xAxis": {"type": "category", "data": list(e["por_estado"])}, "yAxis": {"type": "value"},
                       "series": [{"type": "bar", "data": list(e["por_estado"].values())}]}).classes("w-96 h-64")
            ui.label("Zonas críticas: " + (", ".join(f"{z} ({n})" for z, n in e["zonas"]) or "sin datos"))

        @ui.refreshable
        def usuarios_vista():  # gestión de usuarios (solo administrador)
            cols = [{"name": k, "label": k.capitalize(), "field": k, "align": "left"} for k in ("nombre", "rol")]
            filas = [{"nombre": x.nombre, "rol": x.rol.value} for x in c.listar_usuarios.ejecutar(usuario)]
            ui.table(columns=cols, rows=filas, row_key="nombre").classes("w-full")
            ui.label("Crear usuario").classes("text-lg")
            with ui.row().classes("items-end"):
                n = ui.input("Nombre de usuario")
                p = ui.input("Contraseña", password=True, password_toggle_button=True)
                r = ui.select([x.value for x in Rol], label="Rol", value=Rol.CIUDADANO.value).classes("w-48")

                def crear():
                    try:
                        c.crear_usuario.ejecutar(usuario, n.value, p.value, r.value)
                        ui.notify("Usuario creado", type="positive")
                        usuarios_vista.refresh()
                    except ERRORES as ex:
                        ui.notify(str(ex), type="negative")
                ui.button("Crear", on_click=crear)

        def refrescar():
            lista.refresh()
            mapa.refresh()
            if staff:
                panel_stats.refresh()
            if admin:
                usuarios_vista.refresh()

        with ui.tabs(on_change=lambda: refrescar()) as tabs:
            t1, t2, t3 = ui.tab("Reportar"), ui.tab("Incidentes"), ui.tab("Mapa")
            if staff:
                ui.tab("Panel")
            if admin:
                ui.tab("Usuarios")
        with ui.tab_panels(tabs, value=t1).classes("w-full"):
            with ui.tab_panel(t1):
                formulario()
            with ui.tab_panel(t2):
                with ui.row().classes("items-end"):
                    cat_f = ui.select([x.value for x in Categoria], label="Categoría", clearable=True).classes("w-48")
                    est_f = ui.select([x.value for x in Estado], label="Estado", clearable=True).classes("w-48")
                    zona_f = ui.select(c.zonas.nombres(), label="Zona", clearable=True).classes("w-48")
                    d_f = ui.input("Desde").props("type=date")
                    h_f = ui.input("Hasta").props("type=date")
                    ui.button("Filtrar", on_click=lambda: lista.refresh())
                lista()
            with ui.tab_panel(t3):
                mapa()
            if staff:
                with ui.tab_panel("Panel"):
                    panel_stats()
            if admin:
                with ui.tab_panel("Usuarios"):
                    usuarios_vista()
