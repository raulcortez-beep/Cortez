"""Adaptadores de infraestructura (PostgreSQL, archivos y zonas)."""
import hashlib
import os
import time
import uuid
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor

from .domain import Categoria, Coordenadas, DominioError, Estado, Incidente, Rol, Usuario
from .ports import AlmacenFotos, IncidenteRepositorio, ServicioZonas, UsuarioRepositorio

URL = os.getenv("DATABASE_URL", "postgresql://vinto:vinto123@127.0.0.1:15432/vinto")

class _Postgres:
    def __init__(self, url=URL):
        self.url = url

    def _q(self, sql, params=()):
        con = psycopg2.connect(self.url)
        try:
            with con, con.cursor(cursor_factory=RealDictCursor) as cur:  # 'with con' hace commit
                cur.execute(sql, params)
                return cur.fetchall() if cur.description else []
        finally:
            con.close()

    def _esperar_bd(self):
        for _ in range(20):  # el contenedor tarda unos segundos en arrancar
            try:
                psycopg2.connect(self.url).close()
                return
            except psycopg2.OperationalError:
                time.sleep(2)
        raise RuntimeError("No se pudo conectar a PostgreSQL. ¿Ejecutó 'docker compose up -d'?")


class PostgresIncidenteRepositorio(_Postgres, IncidenteRepositorio):
    def __init__(self, url=URL):
        super().__init__(url)
        self._esperar_bd()
        self._q("""CREATE TABLE IF NOT EXISTS incidentes(id SERIAL PRIMARY KEY, categoria TEXT NOT NULL,
            descripcion TEXT NOT NULL, lat DOUBLE PRECISION, lon DOUBLE PRECISION, zona TEXT, referencia TEXT,
            reportante TEXT, fecha TIMESTAMP, foto TEXT, estado TEXT, responsable TEXT, fecha_atencion TIMESTAMP)""")

    @staticmethod
    def _a_inc(r) -> Incidente:
        return Incidente(Categoria(r["categoria"]), r["descripcion"], Coordenadas(r["lat"], r["lon"]), r["zona"],
                         r["referencia"], r["reportante"], r["fecha"], r["foto"], Estado(r["estado"]),
                         r["responsable"], r["fecha_atencion"], r["id"])

    def guardar(self, i):
        v = (i.categoria.value, i.descripcion, i.coordenadas.lat, i.coordenadas.lon, i.zona, i.referencia,
             i.reportante, i.fecha, i.foto, i.estado.value, i.responsable, i.fecha_atencion)
        if i.id is None:
            i.id = self._q("INSERT INTO incidentes(categoria,descripcion,lat,lon,zona,referencia,reportante,fecha,"
                           "foto,estado,responsable,fecha_atencion) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                           "RETURNING id", v)[0]["id"]
        else:
            self._q("UPDATE incidentes SET categoria=%s,descripcion=%s,lat=%s,lon=%s,zona=%s,referencia=%s,"
                    "reportante=%s,fecha=%s,foto=%s,estado=%s,responsable=%s,fecha_atencion=%s WHERE id=%s", v + (i.id,))
        return i

    def obtener(self, id):
        f = self._q("SELECT * FROM incidentes WHERE id=%s", (id,))
        return self._a_inc(f[0]) if f else None

    def listar(self, categoria=None, estado=None, zona=None, desde=None, hasta=None):
        sql, p = "SELECT * FROM incidentes WHERE TRUE", []
        for col, v in (("categoria", categoria), ("estado", estado), ("zona", zona)):
            if v:
                sql += f" AND {col}=%s"
                p.append(v)
        if desde:
            sql += " AND fecha>=%s"
            p.append(desde)
        if hasta:
            sql += " AND fecha<=%s"
            p.append(hasta)
        return [self._a_inc(r) for r in self._q(sql + " ORDER BY fecha DESC", p)]


def _hash(clave, salt=None):
    salt = salt or os.urandom(8).hex()
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", clave.encode(), salt.encode(), 100_000).hex()


class PostgresUsuarioRepositorio(_Postgres, UsuarioRepositorio):
    def __init__(self, url=URL):
        super().__init__(url)
        self._esperar_bd()
        self._q("CREATE TABLE IF NOT EXISTS usuarios(nombre TEXT PRIMARY KEY, clave TEXT NOT NULL, rol TEXT NOT NULL)")
        if not self._q("SELECT 1 FROM usuarios LIMIT 1"):  # usuarios demo iniciales
            for n, c, r in (("vecino", "vecino123", Rol.CIUDADANO), ("funcionario", "func123", Rol.FUNCIONARIO),
                            ("admin", "admin123", Rol.ADMIN)):
                self.crear(n, c, r)

    def autenticar(self, nombre, clave):
        f = self._q("SELECT clave, rol FROM usuarios WHERE nombre=%s", ((nombre or "").strip(),))
        if f and _hash(clave or "", f[0]["clave"].split("$")[0]) == f[0]["clave"]:
            return Usuario(nombre.strip(), Rol(f[0]["rol"]))
        return None

    def crear(self, nombre, clave, rol):
        try:
            self._q("INSERT INTO usuarios VALUES(%s,%s,%s)", (nombre, _hash(clave), rol.value))
        except psycopg2.IntegrityError:
            raise DominioError("El usuario ya existe")

    def listar(self):
        return [Usuario(f["nombre"], Rol(f["rol"])) for f in self._q("SELECT nombre, rol FROM usuarios ORDER BY nombre")]

    def responsables(self): return ["Cuadrilla Limpieza A", "Cuadrilla Limpieza B", "Control Ambiental"]


class AlmacenFotosLocal(AlmacenFotos):
    def __init__(self, carpeta="uploads"):
        self.dir = Path(carpeta)
        self.dir.mkdir(exist_ok=True)

    def guardar(self, nombre, datos):
        archivo = f"{uuid.uuid4().hex}{Path(nombre).suffix.lower()}"
        (self.dir / archivo).write_bytes(datos)
        return archivo


class ZonasVintoAdapter(ServicioZonas):
    """Adapter: traduce coordenadas a zona (centroides aproximados; ajústelos con datos reales)."""
    ZONAS = {"Vinto Centro": (-17.384, -66.313), "Chiquicollo": (-17.402, -66.330),
             "Linde": (-17.372, -66.295), "Sebastián Pagador": (-17.365, -66.335)}

    def zona_de(self, c):
        return min(self.ZONAS, key=lambda z: (self.ZONAS[z][0] - c.lat) ** 2 + (self.ZONAS[z][1] - c.lon) ** 2)

    def nombres(self): return list(self.ZONAS)
