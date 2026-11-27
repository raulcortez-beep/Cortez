"""Dominio: entidades, objetos de valor y fábrica. Sin dependencias externas."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, Optional


class DominioError(Exception):
    pass


class Categoria(str, Enum):
    BASURA = "Basura"
    VERTIDO = "Vertido Ilegal"
    QUEMA = "Quema"
    RIOS = "Contaminación de Ríos"
    OTRO = "Otro"


class Estado(str, Enum):  # RF-06: orden = flujo permitido
    REPORTADO = "REPORTADO"
    EN_REVISION = "EN REVISIÓN"
    EN_ATENCION = "EN ATENCIÓN"
    ATENDIDO = "ATENDIDO"
    CERRADO = "CERRADO"


class Rol(str, Enum):
    CIUDADANO = "Ciudadano"
    FUNCIONARIO = "Funcionario"
    ADMIN = "Administrador"


@dataclass(frozen=True)
class Coordenadas:  # objeto de valor (RF-03)
    lat: float
    lon: float

    def __post_init__(self):
        if not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise DominioError("Coordenadas fuera de rango")


@dataclass
class Usuario:
    nombre: str
    rol: Rol


@dataclass
class Incidente:
    categoria: Categoria
    descripcion: str
    coordenadas: Coordenadas
    zona: str
    referencia: str
    reportante: str
    fecha: datetime
    foto: Optional[str] = None
    estado: Estado = Estado.REPORTADO
    responsable: Optional[str] = None
    fecha_atencion: Optional[datetime] = None
    id: Optional[int] = None

    def avanzar(self):
        flujo = list(Estado)
        i = flujo.index(self.estado)
        if i == len(flujo) - 1:
            raise DominioError("El incidente ya está CERRADO")
        self.estado = flujo[i + 1]
        if self.estado is Estado.ATENDIDO:
            self.fecha_atencion = datetime.now()

    def asignar(self, responsable: str):
        if not responsable or not responsable.strip():
            raise DominioError("Responsable inválido")
        if self.estado is Estado.CERRADO:
            raise DominioError("No se puede asignar un incidente cerrado")
        self.responsable = responsable


# --- Patrón Factory + OCP: nuevas categorías se registran sin tocar la fábrica
_VALIDADORES: Dict[Categoria, Callable[[str, str], None]] = {}


def validador(cat: Categoria):
    def reg(fn):
        _VALIDADORES[cat] = fn
        return fn
    return reg


@validador(Categoria.VERTIDO)
def _vertido(desc: str, ref: str):
    if not ref.strip():
        raise DominioError("Un vertido ilegal requiere referencias del lugar")


@validador(Categoria.QUEMA)
def _quema(desc: str, ref: str):
    if len(desc.strip()) < 20:
        raise DominioError("Describa la quema con al menos 20 caracteres")


class IncidenteFactory:
    @staticmethod
    def crear(categoria, descripcion, coord, zona, referencia, reportante, fecha) -> Incidente:
        try:
            cat = Categoria(categoria)
        except ValueError:
            raise DominioError("Categoría inválida")
        if len((descripcion or "").strip()) < 10:
            raise DominioError("La descripción debe tener al menos 10 caracteres")
        _VALIDADORES.get(cat, lambda d, r: None)(descripcion, referencia or "")
        return Incidente(cat, descripcion.strip(), coord, zona, (referencia or "").strip(), reportante, fecha)
