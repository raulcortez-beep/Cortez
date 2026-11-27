"""Raíz de composición: aquí se conectan puertos con adaptadores. Ejecutar: python main.py"""
import os
from types import SimpleNamespace
from nicegui import app, ui
from vinto import use_cases as uc
from vinto.infra import AlmacenFotosLocal, PostgresIncidenteRepositorio, PostgresUsuarioRepositorio, ZonasVintoAdapter
from vinto.ui import registrar_paginas


def componer():
    repo, usuarios, fotos, zonas = (PostgresIncidenteRepositorio(), PostgresUsuarioRepositorio(),
                                    AlmacenFotosLocal(), ZonasVintoAdapter())
    os.makedirs("uploads", exist_ok=True)
    app.add_static_files("/uploads", "uploads")
    return SimpleNamespace(
        usuarios=usuarios, zonas=zonas, autenticar=uc.Autenticar(usuarios),
        registrar=uc.RegistrarIncidente(repo, fotos, zonas), consultar=uc.ConsultarIncidentes(repo),
        cambiar_estado=uc.CambiarEstado(repo), asignar=uc.AsignarResponsable(repo),
        estadisticas=uc.ObtenerEstadisticas(repo), listar_usuarios=uc.ListarUsuarios(usuarios),
        crear_usuario=uc.CrearUsuario(usuarios))


if __name__ in {"__main__", "__mp_main__"}:
    registrar_paginas(componer())
    ui.run(title="Incidentes Ambientales – Vinto", storage_secret="cambie-esta-clave", port=8080, reload=False)
