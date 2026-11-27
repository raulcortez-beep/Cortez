"""Casos de uso (capa de aplicación): una clase = una responsabilidad (SRP)."""
from collections import Counter
from pathlib import Path
from .domain import Coordenadas, DominioError, Estado, IncidenteFactory, Rol

STAFF = (Rol.FUNCIONARIO, Rol.ADMIN)
EXT = {".jpg", ".jpeg", ".png", ".webp"}


def _exigir(usuario, *roles):  # RF-10 (RBAC)
    if usuario.rol not in roles:
        raise DominioError("Permiso denegado para su rol")


class Autenticar:
    def __init__(self, usuarios): self.usuarios = usuarios
    def ejecutar(self, nombre, clave): return self.usuarios.autenticar(nombre, clave)


class RegistrarIncidente:  # RF-01..04
    def __init__(self, repo, fotos, zonas):
        self.repo, self.fotos, self.zonas = repo, fotos, zonas

    def ejecutar(self, usuario, categoria, descripcion, lat, lon, referencia, fecha,
                 foto_nombre=None, foto_datos=None):
        coord = Coordenadas(float(lat), float(lon))
        inc = IncidenteFactory.crear(categoria, descripcion, coord, self.zonas.zona_de(coord),
                                     referencia, usuario.nombre, fecha)
        if foto_datos:
            if Path(foto_nombre).suffix.lower() not in EXT:
                raise DominioError("Formato de imagen no válido (use jpg, png o webp)")
            inc.foto = self.fotos.guardar(foto_nombre, foto_datos)
        return self.repo.guardar(inc)


class ConsultarIncidentes:  # RF-05
    def __init__(self, repo): self.repo = repo
    def listar(self, **filtros): return self.repo.listar(**filtros)
    def obtener(self, id): return self.repo.obtener(id)


class CambiarEstado:  # RF-06
    def __init__(self, repo): self.repo = repo

    def ejecutar(self, usuario, id):
        inc = self.repo.obtener(id)
        if inc.estado is Estado.ATENDIDO:  # cerrar = solo administrador
            _exigir(usuario, Rol.ADMIN)
        else:
            _exigir(usuario, *STAFF)
        inc.avanzar()
        return self.repo.guardar(inc)


class AsignarResponsable:  # RF-07
    def __init__(self, repo): self.repo = repo

    def ejecutar(self, usuario, id, responsable):
        _exigir(usuario, Rol.ADMIN)
        inc = self.repo.obtener(id)
        inc.asignar(responsable)
        return self.repo.guardar(inc)


class ObtenerEstadisticas:  # RF-09
    def __init__(self, repo): self.repo = repo

    def ejecutar(self, usuario):
        _exigir(usuario, *STAFF)
        todos = self.repo.listar()
        dur = [(i.fecha_atencion - i.fecha).total_seconds() / 3600 for i in todos if i.fecha_atencion]
        return {
            "total": len(todos),
            "por_estado": dict(Counter(i.estado.value for i in todos)),
            "horas": sum(dur) / len(dur) if dur else 0.0,
            "zonas": Counter(i.zona for i in todos).most_common(3),
        }


class ListarUsuarios:  # solo administrador
    def __init__(self, usuarios): self.usuarios = usuarios

    def ejecutar(self, actor):
        _exigir(actor, Rol.ADMIN)
        return self.usuarios.listar()


class CrearUsuario:  # solo administrador
    def __init__(self, usuarios): self.usuarios = usuarios

    def ejecutar(self, actor, nombre, clave, rol):
        _exigir(actor, Rol.ADMIN)
        nombre = (nombre or "").strip()
        if len(nombre) < 3 or len(clave or "") < 6:
            raise DominioError("Usuario: mínimo 3 caracteres. Contraseña: mínimo 6")
        self.usuarios.crear(nombre, clave, Rol(rol))