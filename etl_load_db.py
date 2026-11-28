"""
ETL: Convierte el dump de SQL Server (dbamlscripote2.sql) a una base de datos SQLite local (aml_data.db)
optimizada con índices para el prototipo del Agente AML.
"""

import os
import re
import sqlite3
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQL_FILE = os.path.join(BASE_DIR, "dbamlscripote2.sql")
DB_FILE = os.path.join(BASE_DIR, "aml_data.db")

INSERT_RE = re.compile(r"^INSERT \[dbo\]\.\[([^\]]+)\]\s*\(([^)]+)\)\s*VALUES\s*\((.*)\)\s*$")
CAST_STR_RE = re.compile(r"^CAST\(N'(.*)'\s+AS\s+\w+(?:\([^)]*\))?\)$", re.IGNORECASE | re.DOTALL)
CAST_NUM_RE = re.compile(r"^CAST\(([-+]?\d+(?:\.\d+)?)\s+AS\s+\w+(?:\([^)]*\))?\)$", re.IGNORECASE)


def parse_values(val_str: str):
    """Parsea la lista de valores de un INSERT de T-SQL manejando strings N'...', comillas '' y CAST(...)."""
    tokens = []
    buf = []
    in_quote = False
    paren_depth = 0
    i = 0
    n = len(val_str)

    while i < n:
        ch = val_str[i]
        if in_quote:
            if ch == "'":
                if i + 1 < n and val_str[i + 1] == "'":
                    buf.append("'")
                    i += 2
                    continue
                else:
                    in_quote = False
                    buf.append(ch)
            else:
                buf.append(ch)
        else:
            if ch == "'":
                in_quote = True
                buf.append(ch)
            elif ch == "(":
                paren_depth += 1
                buf.append(ch)
            elif ch == ")":
                paren_depth -= 1
                buf.append(ch)
            elif ch == "," and paren_depth == 0:
                tokens.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        i += 1

    if buf:
        tokens.append("".join(buf).strip())

    parsed = []
    for tok in tokens:
        if tok.upper() == "NULL":
            parsed.append(None)
        elif tok.startswith("N'") and tok.endswith("'"):
            parsed.append(tok[2:-1].strip())
        elif tok.startswith("'") and tok.endswith("'"):
            parsed.append(tok[1:-1].strip())
        else:
            m_str = CAST_STR_RE.match(tok)
            if m_str:
                parsed.append(m_str.group(1).strip())
                continue
            m_num = CAST_NUM_RE.match(tok)
            if m_num:
                num_s = m_num.group(1)
                parsed.append(float(num_s) if "." in num_s else int(num_s))
                continue
            try:
                parsed.append(float(tok) if "." in tok else int(tok))
            except ValueError:
                parsed.append(tok)
    return parsed


def create_schema(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.executescript(
        """
        DROP TABLE IF EXISTS Transactions;
        DROP TABLE IF EXISTS TransactionsFirts;
        DROP TABLE IF EXISTS uiage;
        DROP TABLE IF EXISTS uiale;
        DROP TABLE IF EXISTS uiccc;

        CREATE TABLE Transactions (
            PetitionId INTEGER PRIMARY KEY,
            TransactionId TEXT,
            ChannelId INTEGER,
            CustomerId TEXT,
            CustomerName TEXT,
            CustomerDateOfBirth TEXT,
            CustomerTypeId INTEGER,
            CustomerIDNumber TEXT,
            CustomerPhoneNumber TEXT,
            CustomerEmail TEXT,
            ProductId INTEGER,
            ProductNumber TEXT,
            DestProductNumber TEXT,
            DestBankId TEXT,
            TransactionTypeId INTEGER,
            TransactionDetail TEXT,
            IpCall TEXT,
            TrustedDevice TEXT,
            GeoLocation TEXT,
            CurrencyId INTEGER,
            CreditAmount REAL,
            DebitAmount REAL,
            CreditExchangeAmount REAL,
            DebitExchangeAmount REAL,
            DateTransaction TEXT,
            DueDateProduct TEXT,
            MccId TEXT,
            PosMode INTEGER,
            CountryCode TEXT,
            SalesTermNumberId TEXT,
            BussinesNumberId TEXT,
            BranchId INTEGER,
            AgencyId INTEGER,
            ProcessingDate TEXT,
            ProcessingHour TEXT,
            InternalUserId TEXT
        );

        CREATE TABLE TransactionsFirts (
            CustomerId TEXT,
            ProductId INTEGER,
            CurrencyId INTEGER,
            ProcessingDate TEXT
        );

        CREATE TABLE uiage (
            uiagendid TEXT,
            uiagecage TEXT,
            uiagetdid INTEGER,
            uiagenomb TEXT,
            uiagefnac TEXT,
            uiagelnac TEXT,
            uiageeciv INTEGER,
            uiageciiu INTEGER,
            uiageprof INTEGER,
            uiagedird TEXT,
            uiagetelf TEXT,
            uiageidcl INTEGER,
            uiageplaa INTEGER,
            uiageagea INTEGER,
            uiagecref INTEGER,
            uiagerseg INTEGER,
            uiagetper INTEGER,
            uiagecarg TEXT,
            uiageempl TEXT,
            uiagedirt TEXT,
            uiagetelt TEXT,
            uiagerefb TEXT,
            uiagepeps INTEGER,
            uiagecres INTEGER,
            uiageclas INTEGER,
            uiageicpa INTEGER,
            uiageorig INTEGER,
            uiagecpai INTEGER,
            uiagecdpt INTEGER,
            uiagecciu INTEGER,
            uiageuser TEXT,
            uiagefpro TEXT,
            uiagehora TEXT,
            uiagefcre TEXT,
            uiagecltr INTEGER,
            uiageccar INTEGER,
            uiagettra INTEGER,
            uiageccol INTEGER,
            uiagecpos TEXT,
            uiagesexo INTEGER,
            uiagefing TEXT,
            uiageapat TEXT,
            uiageamat TEXT,
            uiagenom1 TEXT,
            uiagestat INTEGER,
            uiagemail TEXT,
            uiageacte INTEGER,
            uiageaneg INTEGER,
            uiagepnac INTEGER,
            uiagepres INTEGER,
            uiagearea INTEGER,
            uiagecilt INTEGER,
            uiageagtr INTEGER,
            uiagecins INTEGER,
            uiageccin INTEGER,
            uiagesutr INTEGER,
            uiagestac INTEGER,
            uiageoact INTEGER,
            uiagegins INTEGER,
            uiageforv INTEGER
        );

        CREATE TABLE uiale (
            uialecale INTEGER PRIMARY KEY,
            uialenomb TEXT,
            uialedesc TEXT,
            uialenrie INTEGER,
            uialetipo INTEGER,
            uialessql TEXT,
            uialeacti INTEGER,
            uialeuser TEXT,
            uialefpro TEXT,
            uialehora TEXT,
            uialeatom INTEGER,
            uialecage TEXT,
            uialeidcl INTEGER,
            uialemrcb INTEGER,
            uialestac INTEGER
        );

        CREATE TABLE uiccc (
            uiccccage TEXT,
            uicccidcl INTEGER,
            uicccmorg INTEGER,
            uicccfpro TEXT,
            uiccchora TEXT,
            uicccuser TEXT,
            uicccfexp TEXT,
            uicccglos TEXT,
            uicccmont REAL
        );
        """
    )
    conn.commit()


def create_indexes(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE INDEX idx_tx_customer ON Transactions(CustomerId);
        CREATE INDEX idx_tx_name ON Transactions(CustomerName);
        CREATE INDEX idx_tx_idnum ON Transactions(CustomerIDNumber);
        CREATE INDEX idx_tx_date ON Transactions(ProcessingDate);
        CREATE INDEX idx_tx_dest ON Transactions(DestProductNumber);
        CREATE INDEX idx_tx_amounts ON Transactions(DebitAmount, CreditAmount);

        CREATE INDEX idx_uiage_cage ON uiage(uiagecage);
        CREATE INDEX idx_uiage_ndid ON uiage(uiagendid);
        CREATE INDEX idx_uiage_nomb ON uiage(uiagenomb);
        CREATE INDEX idx_uiage_peps ON uiage(uiagepeps);

        CREATE INDEX idx_uiccc_cage ON uiccc(uiccccage);
        """
    )
    conn.commit()


def detect_encoding(path: str) -> str:
    with open(path, "rb") as fb:
        bom = fb.read(4)
    if bom.startswith(b"\xff\xfe") or bom.startswith(b"\xfe\xff"):
        return "utf-16"
    return "utf-8"


def run_etl():
    if not os.path.exists(SQL_FILE):
        raise FileNotFoundError(f"No se encontró el archivo SQL: {SQL_FILE}")

    t0 = time.time()
    encoding = detect_encoding(SQL_FILE)
    print(f"[ETL] Leyendo {SQL_FILE} (encoding={encoding})...")

    if os.path.exists(DB_FILE):
        os.remove(DB_FILE)

    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA synchronous = OFF;")
    conn.execute("PRAGMA journal_mode = MEMORY;")
    create_schema(conn)

    cur = conn.cursor()
    batches = {}
    counts = {}
    errors = 0
    BATCH_SIZE = 2000

    with open(SQL_FILE, "r", encoding=encoding, errors="ignore") as f:
        for line in f:
            if not line.startswith("INSERT "):
                continue
            m = INSERT_RE.match(line.strip())
            if not m:
                errors += 1
                continue
            table, cols_raw, vals_raw = m.group(1), m.group(2), m.group(3)
            cols = [c.strip().strip("[]") for c in cols_raw.split(",")]
            vals = parse_values(vals_raw)
            if len(cols) != len(vals):
                errors += 1
                continue

            key = (table, tuple(cols))
            if key not in batches:
                batches[key] = []
            batches[key].append(vals)

            if len(batches[key]) >= BATCH_SIZE:
                placeholders = ",".join(["?"] * len(cols))
                col_list = ",".join(cols)
                cur.executemany(
                    f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
                    batches[key],
                )
                counts[table] = counts.get(table, 0) + len(batches[key])
                batches[key].clear()

    # Flush remaining
    for (table, cols), rows in batches.items():
        if rows:
            placeholders = ",".join(["?"] * len(cols))
            col_list = ",".join(cols)
            cur.executemany(
                f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
                rows,
            )
            counts[table] = counts.get(table, 0) + len(rows)

    conn.commit()
    print("[ETL] Creando índices...")
    create_indexes(conn)
    conn.close()

    elapsed = time.time() - t0
    print(f"[ETL] Completado en {elapsed:.2f}s. Errores de parseo: {errors}")
    for tbl, cnt in sorted(counts.items()):
        print(f"  - {tbl}: {cnt:,} registros")


if __name__ == "__main__":
    run_etl()
