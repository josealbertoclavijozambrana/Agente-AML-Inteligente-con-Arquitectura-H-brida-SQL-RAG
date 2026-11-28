"""
Herramientas (Tools) de análisis AML / Prevención de Lavado de Dinero
conectadas a la base de datos SQLite (aml_data.db) generada desde dbamlscripote2.sql.
"""

import math
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "aml_data.db")

CURRENCY_MAP = {
    0: "N/D",
    1: "BOB (Bs.)",
    2: "USD ($us.)",
}


def _get_conn() -> sqlite3.Connection:
    if not os.path.exists(DB_FILE):
        raise FileNotFoundError(
            "No existe aml_data.db. Ejecuta primero: python etl_load_db.py"
        )
    # Conexión estrictamente SOLO LECTURA a nivel de motor SQLite
    db_uri = Path(DB_FILE).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(db_uri, uri=True)
    conn.execute("PRAGMA query_only = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def resumen_general_aml() -> Dict[str, Any]:
    """Obtiene un resumen ejecutivo del portafolio AML: totales de transacciones, clientes,
    rango de fechas, reglas activas y top 10 clientes con mayor volumen transaccional."""
    conn = _get_conn()
    cur = conn.cursor()

    tx_stats = cur.execute(
        """
        SELECT
            COUNT(*) AS total_tx,
            COUNT(DISTINCT CustomerId) AS clientes_activos,
            ROUND(SUM(DebitAmount), 2) AS total_debito,
            ROUND(SUM(CreditAmount), 2) AS total_credito,
            ROUND(AVG(CASE WHEN DebitAmount > 0 THEN DebitAmount END), 2) AS promedio_debito,
            ROUND(MAX(DebitAmount), 2) AS max_debito,
            MIN(ProcessingDate) AS fecha_min,
            MAX(ProcessingDate) AS fecha_max
        FROM Transactions
        """
    ).fetchone()

    total_uiage = cur.execute("SELECT COUNT(*) FROM uiage").fetchone()[0]
    total_uiccc = cur.execute("SELECT COUNT(*) FROM uiccc").fetchone()[0]
    reglas = [dict(r) for r in cur.execute("SELECT uialecale, uialenomb, uialedesc, uialenrie, uialeacti FROM uiale").fetchall()]

    top_clientes = [
        dict(r)
        for r in cur.execute(
            """
            SELECT
                CustomerId,
                MAX(CustomerName) AS CustomerName,
                COUNT(*) AS num_tx,
                ROUND(SUM(DebitAmount + CreditAmount), 2) AS volumen_total,
                ROUND(MAX(DebitAmount), 2) AS max_debito,
                ROUND(AVG(DebitAmount), 2) AS promedio_debito,
                COUNT(DISTINCT DestProductNumber) AS cuentas_destino_distintas
            FROM Transactions
            GROUP BY CustomerId
            ORDER BY volumen_total DESC
            LIMIT 10
            """
        ).fetchall()
    ]

    duplicados = cur.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT UPPER(TRIM(CustomerName)) AS nom
            FROM Transactions
            WHERE CustomerName IS NOT NULL AND TRIM(CustomerName) != ''
            GROUP BY UPPER(TRIM(CustomerName))
            HAVING COUNT(DISTINCT CustomerId) > 1
        )
        """
    ).fetchone()[0]

    pitufeo_casos = cur.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT CustomerId, SUBSTR(ProcessingDate, 1, 10) AS dia
            FROM Transactions
            WHERE DebitAmount > 0
            GROUP BY CustomerId, dia
            HAVING COUNT(*) >= 5 AND SUM(DebitAmount) >= 15000
        )
        """
    ).fetchone()[0]

    conn.close()
    return {
        "estadisticas_transacciones": dict(tx_stats),
        "total_clientes_maestro_uiage": total_uiage,
        "registros_control_uiccc": total_uiccc,
        "clientes_con_multiples_codigos": duplicados,
        "dias_posible_pitufeo_detectados": pitufeo_casos,
        "reglas_alertas_uiale": reglas,
        "top_10_clientes_por_volumen": top_clientes,
    }


def buscar_cliente(termino: str) -> Dict[str, Any]:
    """Busca clientes por nombre parcial, CustomerId o número de documento (CI/NIT)
    en las tablas Transactions, uiage y uiccc. Útil para identificar el CustomerId exacto."""
    conn = _get_conn()
    cur = conn.cursor()
    q = f"%{termino.strip()}%"

    en_tx = [
        dict(r)
        for r in cur.execute(
            """
            SELECT
                CustomerId,
                MAX(CustomerName) AS CustomerName,
                MAX(CustomerIDNumber) AS CustomerIDNumber,
                MAX(CustomerEmail) AS CustomerEmail,
                COUNT(*) AS num_tx,
                ROUND(SUM(DebitAmount + CreditAmount), 2) AS volumen_total,
                ROUND(MAX(DebitAmount), 2) AS max_debito
            FROM Transactions
            WHERE CustomerId LIKE ?
               OR UPPER(CustomerName) LIKE UPPER(?)
               OR CustomerIDNumber LIKE ?
            GROUP BY CustomerId
            ORDER BY volumen_total DESC
            LIMIT 15
            """,
            (q, q, q),
        ).fetchall()
    ]

    en_uiage = [
        dict(r)
        for r in cur.execute(
            """
            SELECT
                uiagecage AS CustomerId,
                uiagenomb AS Nombre,
                uiagendid AS Documento,
                uiagefnac AS FechaNacimiento,
                uiagecarg AS Cargo,
                uiageempl AS Empleador,
                uiagepeps AS IndicadorPEP,
                uiagerseg AS SegmentoRiesgo,
                uiagemail AS Email
            FROM uiage
            WHERE uiagecage LIKE ?
               OR UPPER(uiagenomb) LIKE UPPER(?)
               OR uiagendid LIKE ?
            LIMIT 15
            """,
            (q, q, q),
        ).fetchall()
    ]

    en_uiccc = [
        dict(r)
        for r in cur.execute(
            """
            SELECT uiccccage, uicccglos, uicccmont, uicccfpro, uicccfexp
            FROM uiccc
            WHERE uiccccage LIKE ? OR UPPER(uicccglos) LIKE UPPER(?)
            LIMIT 10
            """,
            (q, q),
        ).fetchall()
    ]

    conn.close()
    return {
        "termino_buscado": termino,
        "coincidencias_transacciones": en_tx,
        "coincidencias_maestro_uiage": en_uiage,
        "coincidencias_control_uiccc": en_uiccc,
    }


def analizar_perfil_cliente(customer_id: str) -> Dict[str, Any]:
    """Realiza un análisis AML integral de un cliente dado su CustomerId:
    perfil KYC (uiage), métricas estadísticas, desviaciones de perfil, posible pitufeo,
    horarios atípicos, concentración de destinos, múltiples códigos de cliente y score de riesgo (0-100)."""
    conn = _get_conn()
    cur = conn.cursor()
    cid = str(customer_id).strip()

    kyc_row = cur.execute(
        """
        SELECT
            uiagecage, uiagenomb, uiagendid, uiagefnac, uiagelnac,
            uiageciiu, uiageprof, uiagedird, uiagetelf, uiagemail,
            uiagecarg, uiageempl, uiagepeps, uiagerseg, uiageclas, uiagefing
        FROM uiage
        WHERE uiagecage = ?
        LIMIT 1
        """,
        (cid,),
    ).fetchone()

    tx_rows = cur.execute(
        """
        SELECT
            PetitionId, ProcessingDate, ProcessingHour,
            DebitAmount, CreditAmount, CurrencyId, ChannelId,
            DestProductNumber, DestBankId, TransactionDetail,
            CustomerName, CustomerIDNumber, IpCall, GeoLocation
        FROM Transactions
        WHERE CustomerId = ?
        ORDER BY ProcessingDate ASC
        """,
        (cid,),
    ).fetchall()

    if not tx_rows and not kyc_row:
        conn.close()
        return {"error": f"No se encontró el cliente con CustomerId '{cid}'."}

    montos = [float(r["DebitAmount"] or 0) + float(r["CreditAmount"] or 0) for r in tx_rows]
    debitos = [float(r["DebitAmount"] or 0) for r in tx_rows if (r["DebitAmount"] or 0) > 0]
    creditos = [float(r["CreditAmount"] or 0) for r in tx_rows if (r["CreditAmount"] or 0) > 0]

    n_tx = len(tx_rows)
    vol_total = round(sum(montos), 2)
    prom = round(vol_total / n_tx, 2) if n_tx else 0.0
    varianza = sum((m - prom) ** 2 for m in montos) / n_tx if n_tx > 1 else 0.0
    std_dev = round(math.sqrt(varianza), 2)
    max_monto = round(max(montos), 2) if montos else 0.0

    # Transacciones con desviación > mean + 2.5*std (mínimo 5,000)
    umbral_desv = max(prom + 2.5 * std_dev, 5000.0)
    tx_desviadas = [
        {
            "PetitionId": r["PetitionId"],
            "fecha": r["ProcessingDate"][:19] if r["ProcessingDate"] else "",
            "monto": round((r["DebitAmount"] or 0) + (r["CreditAmount"] or 0), 2),
            "destino": r["DestProductNumber"],
            "glosa": r["TransactionDetail"],
        }
        for r in tx_rows
        if ((r["DebitAmount"] or 0) + (r["CreditAmount"] or 0)) >= umbral_desv
    ]

    # Agrupación por día para detectar pitufeo / alta frecuencia
    por_dia: Dict[str, List[float]] = {}
    tx_nocturnas = 0
    destinos: Dict[str, Dict[str, Any]] = {}
    monedas: Dict[str, int] = {}

    for r in tx_rows:
        dia = (r["ProcessingDate"] or "")[:10]
        m = (r["DebitAmount"] or 0) + (r["CreditAmount"] or 0)
        por_dia.setdefault(dia, []).append(m)

        hora_str = (r["ProcessingHour"] or "12:00:00")[:2]
        try:
            h = int(hora_str)
            if h >= 22 or h < 6:
                tx_nocturnas += 1
        except ValueError:
            pass

        dest = (r["DestProductNumber"] or "").strip()
        if dest:
            if dest not in destinos:
                destinos[dest] = {"cuenta_destino": dest, "banco": r["DestBankId"], "conteo": 0, "monto_total": 0.0}
            destinos[dest]["conteo"] += 1
            destinos[dest]["monto_total"] = round(destinos[dest]["monto_total"] + m, 2)

        mon = CURRENCY_MAP.get(r["CurrencyId"], str(r["CurrencyId"]))
        monedas[mon] = monedas.get(mon, 0) + 1

    dias_pico = sorted(
        [
            {"fecha": d, "num_tx": len(vals), "monto_dia": round(sum(vals), 2), "max_tx": round(max(vals), 2)}
            for d, vals in por_dia.items()
            if len(vals) >= 4 or sum(vals) >= 20000
        ],
        key=lambda x: x["monto_dia"],
        reverse=True,
    )[:10]

    top_destinos = sorted(destinos.values(), key=lambda x: x["monto_total"], reverse=True)[:8]

    # Verificar múltiples CustomerId para el mismo nombre o documento
    nombre_ref = (tx_rows[0]["CustomerName"] if tx_rows else (kyc_row["uiagenomb"] if kyc_row else "")) or ""
    otros_codigos = []
    if nombre_ref.strip():
        otros_codigos = [
            dict(r)
            for r in cur.execute(
                """
                SELECT CustomerId, COUNT(*) AS num_tx, ROUND(SUM(DebitAmount + CreditAmount), 2) AS volumen
                FROM Transactions
                WHERE UPPER(TRIM(CustomerName)) = UPPER(TRIM(?)) AND CustomerId != ?
                GROUP BY CustomerId
                """,
                (nombre_ref, cid),
            ).fetchall()
        ]

    # Verificar registros en uiccc
    uiccc_rows = [
        dict(r)
        for r in cur.execute(
            "SELECT uiccccage, uicccglos, uicccmont, uicccfpro, uicccfexp FROM uiccc WHERE uiccccage = ?",
            (cid,),
        ).fetchall()
    ]

    # Cálculo de Score AML (0-100) y señales
    score = 10
    senales = []

    if vol_total >= 500000:
        score += 25
        senales.append(f"Volumen acumulado muy alto ({vol_total:,.2f})")
    elif vol_total >= 150000:
        score += 15
        senales.append(f"Volumen acumulado elevado ({vol_total:,.2f})")

    if max_monto >= 50000:
        score += 15
        senales.append(f"Operación individual de alto monto ({max_monto:,.2f})")

    if len(tx_desviadas) > 0:
        score += min(20, 8 + len(tx_desviadas) * 2)
        senales.append(
            f"Desviación de perfil transaccional (Regla 900000): {len(tx_desviadas)} operaciones sobre umbral {umbral_desv:,.2f}"
        )

    if any(d["num_tx"] >= 5 and d["monto_dia"] >= 15000 for d in dias_pico):
        score += 20
        senales.append("Posible estructuración / pitufeo: múltiples operaciones en un mismo día con monto agregado elevado")

    if otros_codigos:
        score += 20
        senales.append(
            f"Identidad fragmentada: mismo nombre opera bajo {len(otros_codigos) + 1} códigos de cliente distintos"
        )

    pct_nocturno = round((tx_nocturnas / n_tx) * 100, 1) if n_tx else 0.0
    if tx_nocturnas >= 5 and pct_nocturno >= 20:
        score += 10
        senales.append(f"Alta actividad en horario nocturno/madrugada ({tx_nocturnas} tx / {pct_nocturno}%)")

    if uiccc_rows:
        score += 15
        senales.append(f"Presenta {len(uiccc_rows)} registro(s) en tabla de control uiccc")

    score = min(100, score)
    nivel = "CRÍTICO" if score >= 75 else ("ALTO" if score >= 55 else ("MEDIO" if score >= 35 else "BAJO"))

    conn.close()
    return {
        "customer_id": cid,
        "nombre": nombre_ref,
        "perfil_kyc_uiage": dict(kyc_row) if kyc_row else None,
        "evaluacion_riesgo_aml": {
            "score": score,
            "nivel": nivel,
            "senales_detectadas": senales,
        },
        "metricas_transaccionales": {
            "total_transacciones": n_tx,
            "volumen_total": vol_total,
            "total_debitos": round(sum(debitos), 2),
            "total_creditos": round(sum(creditos), 2),
            "promedio_por_tx": prom,
            "desviacion_estandar": std_dev,
            "monto_maximo": max_monto,
            "transacciones_nocturnas": tx_nocturnas,
            "porcentaje_nocturno": pct_nocturno,
            "cuentas_destino_distintas": len(destinos),
            "distribucion_monedas": monedas,
        },
        "otros_codigos_mismo_cliente": otros_codigos,
        "dias_pico_o_fraccionamiento": dias_pico,
        "top_transacciones_desviadas": sorted(tx_desviadas, key=lambda x: x["monto"], reverse=True)[:10],
        "top_cuentas_destino": top_destinos,
        "registros_control_uiccc": uiccc_rows,
    }


def detectar_alertas_aml(tipo_alerta: str = "todas", limite: int = 10) -> Dict[str, Any]:
    """Escanea la base de datos en busca de alertas AML por tipología.
    Valores válidos para tipo_alerta: 'todas', 'desviacion_perfil', 'pitufeo',
    'multiples_codigos', 'horario_inusual', 'alto_volumen'."""
    conn = _get_conn()
    cur = conn.cursor()
    lim = max(1, min(int(limite), 30))
    tipo = (tipo_alerta or "todas").lower().strip()
    resultado: Dict[str, Any] = {"tipo_solicitado": tipo}

    if tipo in ("todas", "alto_volumen"):
        resultado["alto_volumen"] = [
            dict(r)
            for r in cur.execute(
                """
                SELECT
                    CustomerId,
                    MAX(CustomerName) AS CustomerName,
                    COUNT(*) AS num_tx,
                    ROUND(SUM(DebitAmount + CreditAmount), 2) AS volumen_total,
                    ROUND(MAX(DebitAmount), 2) AS max_tx,
                    ROUND(AVG(DebitAmount), 2) AS prom_tx
                FROM Transactions
                GROUP BY CustomerId
                ORDER BY volumen_total DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        ]

    if tipo in ("todas", "desviacion_perfil"):
        resultado["desviacion_perfil"] = [
            dict(r)
            for r in cur.execute(
                """
                WITH stats AS (
                    SELECT CustomerId, AVG(DebitAmount) AS avg_amt, COUNT(*) AS cnt
                    FROM Transactions
                    WHERE DebitAmount > 0
                    GROUP BY CustomerId
                    HAVING cnt >= 5
                )
                SELECT
                    t.PetitionId,
                    t.CustomerId,
                    t.CustomerName,
                    SUBSTR(t.ProcessingDate, 1, 19) AS fecha,
                    ROUND(t.DebitAmount, 2) AS monto,
                    ROUND(s.avg_amt, 2) AS promedio_cliente,
                    ROUND(t.DebitAmount / NULLIF(s.avg_amt, 0), 2) AS factor_desviacion,
                    t.DestProductNumber,
                    t.TransactionDetail
                FROM Transactions t
                JOIN stats s ON t.CustomerId = s.CustomerId
                WHERE t.DebitAmount >= 10000 AND t.DebitAmount >= s.avg_amt * 4
                ORDER BY factor_desviacion DESC, t.DebitAmount DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        ]

    if tipo in ("todas", "pitufeo"):
        resultado["pitufeo_estructuracion"] = [
            dict(r)
            for r in cur.execute(
                """
                SELECT
                    CustomerId,
                    MAX(CustomerName) AS CustomerName,
                    SUBSTR(ProcessingDate, 1, 10) AS fecha,
                    COUNT(*) AS tx_en_el_dia,
                    ROUND(SUM(DebitAmount), 2) AS monto_acumulado_dia,
                    ROUND(AVG(DebitAmount), 2) AS monto_promedio_dia,
                    ROUND(MAX(DebitAmount), 2) AS monto_max_dia
                FROM Transactions
                WHERE DebitAmount > 0
                GROUP BY CustomerId, fecha
                HAVING tx_en_el_dia >= 5 AND monto_acumulado_dia >= 15000
                ORDER BY monto_acumulado_dia DESC, tx_en_el_dia DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        ]

    if tipo in ("todas", "multiples_codigos"):
        resultado["multiples_codigos_cliente"] = [
            dict(r)
            for r in cur.execute(
                """
                SELECT
                    UPPER(TRIM(CustomerName)) AS nombre_cliente,
                    COUNT(DISTINCT CustomerId) AS cantidad_codigos,
                    GROUP_CONCAT(DISTINCT CustomerId) AS codigos_customer_id,
                    COUNT(*) AS total_tx,
                    ROUND(SUM(DebitAmount + CreditAmount), 2) AS volumen_combinado
                FROM Transactions
                WHERE CustomerName IS NOT NULL AND TRIM(CustomerName) != ''
                GROUP BY UPPER(TRIM(CustomerName))
                HAVING cantidad_codigos > 1
                ORDER BY volumen_combinado DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        ]

    if tipo in ("todas", "horario_inusual"):
        resultado["horario_inusual_madrugada"] = [
            dict(r)
            for r in cur.execute(
                """
                SELECT
                    CustomerId,
                    MAX(CustomerName) AS CustomerName,
                    COUNT(*) AS tx_madrugada,
                    ROUND(SUM(DebitAmount + CreditAmount), 2) AS monto_madrugada
                FROM Transactions
                WHERE CAST(SUBSTR(ProcessingHour, 1, 2) AS INTEGER) BETWEEN 0 AND 5
                GROUP BY CustomerId
                HAVING tx_madrugada >= 4 AND monto_madrugada >= 5000
                ORDER BY monto_madrugada DESC
                LIMIT ?
                """,
                (lim,),
            ).fetchall()
        ]

    conn.close()
    return resultado


def obtener_transacciones_cliente(
    customer_id: str, limite: int = 20, ordenar_por: str = "monto_desc"
) -> Dict[str, Any]:
    """Lista las transacciones detalladas de un cliente específico.
    ordenar_por puede ser 'monto_desc', 'fecha_desc' o 'fecha_asc'."""
    conn = _get_conn()
    cur = conn.cursor()
    lim = max(1, min(int(limite), 50))
    order_clause = {
        "monto_desc": "(DebitAmount + CreditAmount) DESC",
        "fecha_desc": "ProcessingDate DESC",
        "fecha_asc": "ProcessingDate ASC",
    }.get(ordenar_por, "(DebitAmount + CreditAmount) DESC")

    rows = [
        dict(r)
        for r in cur.execute(
            f"""
            SELECT
                PetitionId,
                SUBSTR(ProcessingDate, 1, 19) AS fecha,
                ProcessingHour AS hora,
                DebitAmount AS debito,
                CreditAmount AS credito,
                CurrencyId AS moneda_id,
                ChannelId AS canal_id,
                ProductNumber AS cuenta_origen,
                DestProductNumber AS cuenta_destino,
                DestBankId AS banco_destino,
                TransactionDetail AS glosa,
                IpCall AS ip,
                GeoLocation AS geolocalizacion
            FROM Transactions
            WHERE CustomerId = ?
            ORDER BY {order_clause}
            LIMIT ?
            """,
            (str(customer_id).strip(), lim),
        ).fetchall()
    ]
    conn.close()
    return {"customer_id": customer_id, "cantidad_mostrada": len(rows), "transacciones": rows}


def listar_reglas_y_controles() -> Dict[str, Any]:
    """Devuelve las reglas de alertas AML configuradas en uiale y una muestra
    de observaciones de cumplimiento registradas en uiccc."""
    conn = _get_conn()
    cur = conn.cursor()
    reglas = [dict(r) for r in cur.execute("SELECT * FROM uiale").fetchall()]
    controles = [
        dict(r)
        for r in cur.execute(
            """
            SELECT uiccccage, uicccglos, uicccmont, uicccfpro, uicccfexp, uicccuser
            FROM uiccc
            ORDER BY uicccmont DESC, uicccfpro DESC
            LIMIT 15
            """
        ).fetchall()
    ]
    conn.close()
    return {"reglas_uiale": reglas, "muestra_controles_uiccc": controles}


def generar_borrador_ros(customer_id: str, motivo_principal: str = "") -> Dict[str, Any]:
    """Recopila el paquete de evidencia estructurado para redactar un Reporte de Operación Sospechosa (ROS / UIF)
    sobre un cliente, incluyendo perfil KYC, alertas, montos y transacciones más relevantes."""
    perfil = analizar_perfil_cliente(customer_id)
    if "error" in perfil:
        return perfil
    top_tx = obtener_transacciones_cliente(customer_id, limite=10, ordenar_por="monto_desc")
    return {
        "tipo_documento": "BORRADOR_ROS_UIF",
        "motivo_principal_indicado": motivo_principal or "Análisis integral de operaciones inusuales",
        "resumen_sujeto_investigado": {
            "customer_id": perfil["customer_id"],
            "nombre": perfil["nombre"],
            "kyc": perfil["perfil_kyc_uiage"],
        },
        "evaluacion_riesgo": perfil["evaluacion_riesgo_aml"],
        "metricas_clave": perfil["metricas_transaccionales"],
        "otros_codigos_vinculados": perfil["otros_codigos_mismo_cliente"],
        "dias_sospechosos": perfil["dias_pico_o_fraccionamiento"][:5],
        "principales_operaciones": top_tx["transacciones"],
        "principales_contrapartes": perfil["top_cuentas_destino"][:5],
    }


from rag_vector_store import buscar_normativa_aml

ALL_TOOLS = [
    resumen_general_aml,
    buscar_cliente,
    analizar_perfil_cliente,
    detectar_alertas_aml,
    obtener_transacciones_cliente,
    listar_reglas_y_controles,
    generar_borrador_ros,
    buscar_normativa_aml,
]

TOOL_REGISTRY = {fn.__name__: fn for fn in ALL_TOOLS}
