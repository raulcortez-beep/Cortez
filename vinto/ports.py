"""Puertos (interfaces) del hexágono. El dominio y los casos de uso solo dependen de esto (DIP)."""
from abc import ABC, abstractmethod
from typing import List, Optional
from .domain import Coordenadas, Incidente, Usuario


class IncidenteRepositorio(ABC):
    @abstractmethod
    def guardar(self, inc: Incidente) -> Incidente: ...
    @abstractmethod
    def obtener(self, id: int) -> Optional[Incidente]: ...
    @abstractmethod
    def listar(self, categoria=None, estado=None, zona=None, desde=None, hasta=None) -> List[Incidente]: ...


class UsuarioRepositorio(ABC):
    @abstractmethod
    def autenticar(self, nombre: str, clave: str) -> Optional[Usuario]: ...
    @abstractmethod
    def responsables(self) -> List[str]: ...
    @abstractmethod
    def listar(self) -> List[Usuario]: ...
    @abstractmethod
    def crear(self, nombre: str, clave: str, rol) -> None: ...


class AlmacenFotos(ABC):
    @abstractmethod
    def guardar(self, nombre: str, datos: bytes) -> str: ...


class ServicioZonas(ABC):
    @abstractmethod
    def zona_de(self, c: Coordenadas) -> str: ...
    @abstractmethod
    def nombres(self) -> List[str]: ...