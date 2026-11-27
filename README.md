# Reporte de Incidentes Medio Ambientales – Municipio de Vinto (MVP)

## Ejecutar (requiere Python 3.10+ y Docker Desktop abierto)
```bash
docker compose up -d                      # levanta PostgreSQL (puerto 5432)
python -m venv .venv && .venv\Scripts\activate    # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest                                    # pruebas (no necesitan la BD)
python main.py                            # abrir http://localhost:8080
```
Detener la BD: `docker compose down` (los datos se conservan; `docker compose down -v` los borra).
Otra BD: variable de entorno `DATABASE_URL=postgresql://usuario:clave@host:5432/bd`.

## Usuarios demo y permisos
| Usuario | Clave | Rol | Puede |
|---|---|---|---|
| vecino | vecino123 | Ciudadano | Reportar, consultar, ver mapa |
| funcionario | func123 | Funcionario | + Panel, avanzar estados hasta ATENDIDO |
| admin | admin123 | Administrador | + asignar responsables, cerrar incidentes, pestaña Usuarios (ver/crear) |

## Arquitectura (hexagonal)
`domain.py` (entidades, Factory) · `ports.py` (interfaces, DIP) · `use_cases.py` (SRP, RBAC) ·
`infra.py` (adaptadores PostgreSQL, archivos y `ZonasVintoAdapter`) · `ui.py` (NiceGUI) · `main.py` (composición).
