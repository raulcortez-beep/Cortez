from datetime import datetime
import pytest
from vinto import use_cases as uc
from vinto.domain import DominioError, Rol, Usuario
from vinto.ports import AlmacenFotos, IncidenteRepositorio, ServicioZonas


class RepoMem(IncidenteRepositorio):
    def __init__(self): self.d = {}
    def guardar(self, i):
        i.id = i.id or len(self.d) + 1
        self.d[i.id] = i
        return i
    def obtener(self, id): return self.d.get(id)
    def listar(self, **f): return list(self.d.values())


class FotosFalsas(AlmacenFotos):
    def guardar(self, n, d): return "f.png"


class ZonasFalsas(ServicioZonas):
    def zona_de(self, c): return "Vinto Centro"
    def nombres(self): return ["Vinto Centro"]


vecino, func = Usuario("v", Rol.CIUDADANO), Usuario("f", Rol.FUNCIONARIO)


@pytest.fixture
def ctx():
    r = RepoMem()
    return r, uc.RegistrarIncidente(r, FotosFalsas(), ZonasFalsas())


def reg(caso, **kw):
    a = dict(usuario=vecino, categoria="Basura", descripcion="Basura acumulada en la esquina", lat=-17.38,
             lon=-66.31, referencia="Plaza", fecha=datetime.now())
    a.update(kw)
    return caso.ejecutar(**a)


def test_registro_ok(ctx):
    assert reg(ctx[1]).id == 1


def test_coordenadas_invalidas(ctx):
    with pytest.raises(DominioError):
        reg(ctx[1], lat=200)


def test_imagen_invalida(ctx):
    with pytest.raises(DominioError):
        reg(ctx[1], foto_nombre="x.exe", foto_datos=b"1")


def test_vertido_requiere_referencia(ctx):
    with pytest.raises(DominioError):
        reg(ctx[1], categoria="Vertido Ilegal", referencia="")


def test_flujo_completo_y_cierre(ctx):
    r, caso = ctx
    i = reg(caso)
    for _ in range(3):
        uc.CambiarEstado(r).ejecutar(func, i.id)
    with pytest.raises(DominioError):  # el funcionario no puede cerrar
        uc.CambiarEstado(r).ejecutar(func, i.id)
    uc.CambiarEstado(r).ejecutar(admin, i.id)
    assert r.obtener(i.id).estado.value == "CERRADO"
    with pytest.raises(DominioError):
        uc.CambiarEstado(r).ejecutar(admin, i.id)


def test_ciudadano_no_gestiona(ctx):
    r, caso = ctx
    i = reg(caso)
    with pytest.raises(DominioError):
        uc.CambiarEstado(r).ejecutar(vecino, i.id)


def test_estadisticas(ctx):
    r, caso = ctx
    reg(caso)
    assert uc.ObtenerEstadisticas(r).ejecutar(func)["total"] == 1


from vinto.ports import UsuarioRepositorio

admin = Usuario("a", Rol.ADMIN)


class UsuariosFalsos(UsuarioRepositorio):
    def __init__(self): self.d = []
    def autenticar(self, n, c): return None
    def responsables(self): return []
    def listar(self): return list(self.d)
    def crear(self, n, c, r): self.d.append(Usuario(n, r))


def test_solo_admin_asigna(ctx):
    r, caso = ctx
    i = reg(caso)
    with pytest.raises(DominioError):
        uc.AsignarResponsable(r).ejecutar(func, i.id, "Cuadrilla A")
    assert uc.AsignarResponsable(r).ejecutar(admin, i.id, "Cuadrilla A").responsable == "Cuadrilla A"


def test_solo_admin_gestiona_usuarios():
    u = UsuariosFalsos()
    uc.CrearUsuario(u).ejecutar(admin, "maria", "secreta1", "Funcionario")
    assert [x.nombre for x in uc.ListarUsuarios(u).ejecutar(admin)] == ["maria"]
    with pytest.raises(DominioError):
        uc.CrearUsuario(u).ejecutar(func, "pedro", "secreta1", "Ciudadano")
    with pytest.raises(DominioError):
        uc.ListarUsuarios(u).ejecutar(vecino)
