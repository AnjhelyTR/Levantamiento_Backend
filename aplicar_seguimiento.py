"""Preparación explícita de las tablas nuevas; no se ejecuta al arrancar la API."""
from pathlib import Path
from repositories import database


def main():
    script = (Path(__file__).parent / "sql" / "002_seguimiento.sql").read_text(encoding="utf-8")
    # Este archivo contiene dos CREATE TABLE sin procedimientos ni literales con ;.
    sql = "\n".join(line for line in script.splitlines() if not line.lstrip().startswith("--"))
    with database.get_connection() as connection:
        with connection.cursor() as cursor:
            for statement in sql.split(";"):
                if statement.strip():
                    cursor.execute(statement)
        connection.commit()
    print("Tablas de resultados y notificaciones listas. Se conservaron los datos existentes.")


if __name__ == "__main__":
    main()
