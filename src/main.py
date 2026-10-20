from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import pymysql
pymysql.install_as_MySQLdb()  # Esto permite seguir usando MySQLdb como alias
import MySQLdb  
from opcua import Client
from pydantic import BaseModel
from typing import List, Optional
import os
from datetime import datetime
from collections import defaultdict
from contextlib import contextmanager
from fastapi.responses import StreamingResponse
import io
import csv

app = FastAPI(title="OPC UA REST API", version="1.0.0")

DEFAULT_LIMIT = int(os.getenv("AVERAGE_LIMIT", 5))  # 5 es valor por defecto si no existe variable

# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Modelos Pydantic
class TagValue(BaseModel):
    tag_name: str
    value: Optional[float]
    timestamp: Optional[datetime]
    quality: Optional[str]

class TagWriteRequest(BaseModel):
    tag_name: str
    value: float

class MultiTagRequest(BaseModel):
    tag_names: Optional[List[str]] = []
    limit: Optional[int] = 1

class HistoryRequest(BaseModel):
    tag_names: List[str]
    start: str
    end: str

# Conexión a MariaDB
def get_db():
    return MySQLdb.connect(
        host=os.getenv("DB_HOST", "db"),
        user=os.getenv("DB_USER", "opcua"),
        passwd=os.getenv("DB_PASSWORD", "ceamsa"),
        db=os.getenv("DB_NAME", "opcua_data"),
    )

# Conexión OPC UA
def get_opcua_client():
    client = Client(os.getenv("OPCUA_SERVER_URL"))
    
    try:
        client.connect()
        return client
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OPC UA Connection Error: {str(e)}")

@app.get("/tags", response_model=List[str])
async def get_available_tags():
    """Devuelve lista de tags disponibles"""
    try:
        with get_db() as db_conn:
            cursor = db_conn.cursor()
            cursor.execute("SELECT DISTINCT node_id FROM opcua_data")
            return [row[0] for row in cursor.fetchall()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

from fastapi import APIRouter
from typing import List
from collections import defaultdict

from fastapi import Body

@app.post("/tags/latest", response_model=List[TagValue])
async def get_latest_values():
    try:
        with get_db() as db_conn:
            cursor = db_conn.cursor(MySQLdb.cursors.DictCursor)

            query = """
                SELECT node_id AS tag_name, value, timestamp, quality
                FROM opcua_data
                ORDER BY node_id, timestamp DESC
            """
            cursor.execute(query)
            rows = cursor.fetchall()

            from collections import defaultdict
            grouped = defaultdict(list)
            limit = 1  # Fijo a 1 porque no hay entrada para cambiarlo

            for row in rows:
                if len(grouped[row['tag_name']]) < limit:
                    grouped[row['tag_name']].append(row)

            result = [row for sublist in grouped.values() for row in sublist]
            return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/tags/latest2", response_model=List[TagValue])
def get_latest_values():  # ⬅️ síncrono (correcto con MySQLdb)
    try:
        with get_db() as db_conn:
            cursor = db_conn.cursor(MySQLdb.cursors.DictCursor)

            query = """
                SELECT t.node_id AS tag_name,
                       t.value,
                       t.timestamp,
                       t.quality
                FROM opcua_data t
                JOIN (
                    SELECT node_id, MAX(timestamp) AS max_ts
                    FROM opcua_data
                    GROUP BY node_id
                ) latest
                ON t.node_id = latest.node_id
                AND t.timestamp = latest.max_ts
            """

            cursor.execute(query)
            return cursor.fetchall()

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




#Endpoint para el historico de un tag
#http://localhost:8000/tags/TT260/history?limit=20

@app.get("/tags/{tag_name}/history", response_model=List[TagValue])
async def get_tag_history(tag_name: str, limit: int = 100):
    """Obtiene el historial de un tag específico"""
    try:
        with get_db() as db_conn:
            cursor = db_conn.cursor(MySQLdb.cursors.DictCursor)
            cursor.execute("""
                SELECT node_id as tag_name, value, timestamp, quality
                FROM opcua_data
                WHERE node_id = %s
                ORDER BY timestamp DESC
                LIMIT %s
            """, (tag_name, limit))
            return cursor.fetchall()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/tags/write")
async def write_tag(request: TagWriteRequest):
    """Escribe un valor en un tag OPC UA"""
    client = None
    try:
        #client = get_opcua_client()
        #node = client.get_node(f"ns=2;s={request.tag_name}")
        #node.set_value(request.value)
        print("No se envia por opcua de momento")
        
        # Registrar la escritura en la base de datos
        with get_db() as db_conn:
            cursor = db_conn.cursor()
            cursor.execute("""
                INSERT INTO opcua_data 
                (node_id, value, status_code, quality) 
                VALUES (%s, %s, %s, %s)
            """, (request.tag_name, request.value, 1, "Written"))
            db_conn.commit()
        
        return {"message": f"Tag {request.tag_name} actualizado correctamente"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if client:
            client.disconnect()

class BulkTagValue(BaseModel):
    tag_name: str
    value: Optional[float]
    timestamp: Optional[datetime]
    quality: Optional[str] = "Good"
    status_code: Optional[int] = 0

@app.post("/tags/bulk")
def insert_bulk(values: List[BulkTagValue]):
    """Inserta múltiples valores de tags en opcua_data (usado por el API Collector)."""
    if not values:
        return {"inserted": 0}
    try:
        rows = [
            (
                v.tag_name,
                v.value,
                v.status_code if v.status_code is not None else 0,
                v.quality or "Good",
                v.timestamp or datetime.now(),
            )
            for v in values
        ]
        with get_db() as db_conn:
            cursor = db_conn.cursor()
            cursor.executemany("""
                INSERT INTO opcua_data (node_id, value, status_code, quality, timestamp)
                VALUES (%s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE value=VALUES(value), quality=VALUES(quality)
            """, rows)
            db_conn.commit()
        return {"inserted": len(rows)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Endpoint de verificación de salud"""
    try:
        with get_db() as db_conn:
            db_conn.ping()
        return {"status": "healthy"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
class TagAverage(BaseModel):
    tag_name: str
    average_value: float
    
@app.post("/tags/average", response_model=List[TagAverage])
async def get_average_values(limit: Optional[int] = Query(DEFAULT_LIMIT, gt=0, description="Cantidad de valores más recientes a considerar para la media")):
    try:
        with get_db() as db_conn:
            cursor = db_conn.cursor(MySQLdb.cursors.DictCursor)

            # Subconsulta para limitar los últimos X valores por tag
            query = f"""
                SELECT node_id AS tag_name, AVG(value) AS average_value
                FROM (
                    SELECT node_id, value
                    FROM (
                        SELECT node_id, value, timestamp,
                            ROW_NUMBER() OVER (PARTITION BY node_id ORDER BY timestamp DESC) AS rn
                        FROM opcua_data
                    ) AS ranked
                    WHERE rn <= {limit}
                ) AS limited
                GROUP BY node_id
            """

            cursor.execute(query)
            rows = cursor.fetchall()
            return rows

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/tags/history/csv")
async def export_history_csv(request: dict):
    try:
        tags = request.get("tag_names", [])
        start = request.get("start")
        end = request.get("end")

        if not tags or not start or not end:
            raise ValueError("Faltan tags o fechas")

        # Convertir T a espacio si viene en formato ISO
        start = start.replace("T", " ")
        end = end.replace("T", " ")

        # Conexión a la base de datos
        with get_db() as db_conn:
            cursor = db_conn.cursor(MySQLdb.cursors.DictCursor)
            format_strings = ",".join(["%s"] * len(tags))
            query = f"""
                SELECT node_id, value, timestamp, quality
                FROM opcua_data
                WHERE node_id IN ({format_strings})
                AND timestamp BETWEEN %s AND %s
                ORDER BY timestamp ASC
            """
            cursor.execute(query, (*tags, start, end))
            rows = cursor.fetchall()

        if not rows:
            raise ValueError("No se encontraron datos para los tags y fechas indicadas")

        # Crear CSV
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["tag_name","value","timestamp","quality"])
        for row in rows:
            writer.writerow([row["node_id"], row["value"], row["timestamp"], row["quality"]])
        output.seek(0)

        return StreamingResponse(
            io.BytesIO(output.getvalue().encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=historico.csv"}
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))