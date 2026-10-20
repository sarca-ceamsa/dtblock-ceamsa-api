# CEAMSA API DTBlock

API REST construida con FastAPI que expone los datos OPC UA almacenados en MariaDB.

## Endpoints principales

| Ruta                        | Método | Descripción                          |
|-----------------------------|--------|--------------------------------------|
| `/health`                   | GET    | Estado del servicio                  |
| `/tags`                     | GET    | Lista de tags disponibles            |
| `/tags/latest`              | POST   | Último valor de cada tag             |
| `/tags/latest2`             | POST   | Último valor con JOIN optimizado     |
| `/tags/{tag}/history`       | GET    | Historial de un tag                  |
| `/tags/average`             | POST   | Media de los últimos N valores       |
| `/tags/history/csv`         | POST   | Exportar histórico a CSV             |
| `/tags/write`               | POST   | Escribir un valor en la BD           |

## Dependencias
- DTBlock `ceamsa/mariadb:1.0.0`

## Variables de entorno requeridas

| Variable    | Descripción              |
|-------------|--------------------------|
| DB_HOST     | Host de MariaDB          |
| DB_USER     | Usuario de la BD         |
| DB_PASSWORD | Contraseña               |
| DB_NAME     | Nombre de la base datos  |

## Puerto expuesto
8000 (HTTP/REST)
