# dbio.py
"""
Layer di accesso al DB (SQLite) per 'Analisi Batterie'.
Contiene funzioni CRUD e utilità per estrarre serie temporali.
"""

import sqlite3
from collections import defaultdict
from typing import Iterable, List, Tuple, Dict, Any, Optional

from .constants import DB_PATH


# ---------- Setup & connessione ----------

# --- sostituisci db_connect con questa ---
def db_connect():
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    # misure (già esistente)
    conn.execute("""CREATE TABLE IF NOT EXISTS misure(
        id   TEXT NOT NULL,
        tipo TEXT NOT NULL,
        ts   TEXT NOT NULL,
        vtot REAL NOT NULL,
        vpc  REAL NOT NULL,
        dod  REAL NOT NULL,
        soc  REAL NOT NULL
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_misure_id_ts ON misure(id, ts)")

    # nuove tabelle per schede e manutenzioni
    conn.execute("""CREATE TABLE IF NOT EXISTS batterie(
        id TEXT PRIMARY KEY,
        tipo TEXT,
        marca TEXT, modello TEXT, seriale TEXT,
        capacita_ah REAL, tensione_v REAL, n_celle INTEGER,
        data_install TEXT, ubicazione TEXT,
        soc_low REAL DEFAULT 20.0, soc_high REAL DEFAULT 95.0,
        note TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS manutenzioni(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bid TEXT NOT NULL,
        ts  TEXT NOT NULL,
        tipo TEXT,
        descr TEXT
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_man_bid_ts ON manutenzioni(bid, ts)")
    conn.commit()
    return conn



# ---------- Insert/Update/Delete ----------

def db_insert_many(conn: sqlite3.Connection,
                   rows: Iterable[Tuple[str, str, str, float, float, float, float]]) -> int:
    """
    Inserisce più righe:
    rows: iterable di tuple (id, tipo, ts, vtot, vpc, dod, soc)
    Ritorna il numero di righe inserite.
    """
    rows = list(rows)
    if not rows:
        return 0
    conn.executemany(
        "INSERT INTO misure(id,tipo,ts,vtot,vpc,dod,soc) VALUES(?,?,?,?,?,?,?)",
        rows
    )
    conn.commit()
    return len(rows)


def db_update_row(conn: sqlite3.Connection, rowid: int, new: Dict[str, Any]) -> int:
    """
    Aggiorna campi della riga con rowid dato.
    new può contenere sottoinsieme di: id,tipo,ts,vtot,vpc,dod,soc
    Ritorna 1 se aggiornata, 0 altrimenti.
    """
    cols, params = [], []
    for k in ("id", "tipo", "ts", "vtot", "vpc", "dod", "soc"):
        if k in new:
            cols.append(f"{k}=?")
            params.append(new[k])
    if not cols:
        return 0
    params.append(rowid)
    conn.execute(f"UPDATE misure SET {', '.join(cols)} WHERE rowid=?", params)
    conn.commit()
    return 1


def db_delete_rows(conn: sqlite3.Connection, rowids: Iterable[int]) -> int:
    """
    Elimina più righe per rowid. Ritorna quante righe sono state cancellate.
    """
    ids = list(rowids)
    if not ids:
        return 0
    q = "DELETE FROM misure WHERE rowid IN ({})".format(",".join("?" * len(ids)))
    conn.execute(q, ids)
    conn.commit()
    return conn.total_changes


def db_rename_id(conn: sqlite3.Connection, old_id: str, new_id: str,
                 new_tipo: Optional[str] = None) -> int:
    """
    Rinomina tutte le righe con ID = old_id → new_id.
    Se new_tipo è 'PB' o 'MB', aggiorna anche il tipo.
    Ritorna quante righe sono state toccate.
    """
    if not new_id:
        return 0
    if new_tipo in ("PB", "MB"):
        conn.execute("UPDATE misure SET id=?, tipo=? WHERE id=?", (new_id, new_tipo, old_id))
    else:
        conn.execute("UPDATE misure SET id=? WHERE id=?", (new_id, old_id))
    conn.commit()
    return conn.total_changes


def db_delete_id(conn: sqlite3.Connection, ident: str) -> int:
    """
    Elimina tutte le righe con ID = ident. Ritorna quante righe sono state cancellate.
    """
    conn.execute("DELETE FROM misure WHERE id=?", (ident,))
    conn.commit()
    return conn.total_changes


# ---------- Query ----------

def db_fetch_ids(conn: sqlite3.Connection, tipo: Optional[str] = None) -> List[str]:
    """
    Elenca gli ID presenti, opzionalmente filtrando per tipo ('PB'/'MB').
    """
    cur = conn.cursor()
    if tipo in ("PB", "MB"):
        cur.execute("SELECT DISTINCT id FROM misure WHERE tipo=? ORDER BY id", (tipo,))
    else:
        cur.execute("SELECT DISTINCT id FROM misure ORDER BY id")
    return [r[0] for r in cur.fetchall()]


def db_fetch_rows(conn: sqlite3.Connection,
                  tipo: Optional[str] = None,
                  id_filter: Optional[str] = None,
                  date_from: Optional[str] = None,
                  date_to: Optional[str] = None,
                  limit: int = 5000) -> List[Tuple[int, str, str, str, float, float, float, float]]:
    """
    Estrae righe ordinate per ts ASC.
    Ritorna tuple: (rowid, id, tipo, ts, vtot, vpc, dod, soc)
    """
    q = "SELECT rowid, id, tipo, ts, vtot, vpc, dod, soc FROM misure WHERE 1=1"
    params: List[Any] = []
    if tipo in ("PB", "MB"):
        q += " AND tipo=?"; params.append(tipo)
    if id_filter:
        q += " AND id=?"; params.append(id_filter)
    if date_from:
        q += " AND ts>=?"; params.append(date_from)
    if date_to:
        q += " AND ts<=?"; params.append(date_to)
    q += " ORDER BY ts ASC"
    if limit:
        q += f" LIMIT {int(limit)}"
    cur = conn.execute(q, params)
    return cur.fetchall()


def db_fetch_series(conn: sqlite3.Connection,
                    ids: Iterable[str],
                    dt_from: Optional[str] = None,
                    dt_to: Optional[str] = None) -> Dict[str, List[Tuple[str, float]]]:
    """
    Ritorna una mappa {id: [(ts, soc), ...]} ordinata per ts ASC,
    utile per i grafici/relazioni.
    """
    ids = list(ids)
    if not ids:
        return {}
    q = "SELECT id, ts, soc FROM misure WHERE id IN ({})".format(",".join("?" * len(ids)))
    params: List[Any] = list(ids)
    if dt_from:
        q += " AND ts>=?"; params.append(dt_from)
    if dt_to:
        q += " AND ts<=?"; params.append(dt_to)
    q += " ORDER BY ts ASC"
    cur = conn.execute(q, params)
    series: Dict[str, List[Tuple[str, float]]] = defaultdict(list)
    for bid, ts, soc in cur.fetchall():
        series[bid].append((ts, soc))
    return series
# -------- Batteria: CRUD --------
def batt_get(conn, bid: str):
    cur = conn.execute("SELECT id,tipo,marca,modello,seriale,capacita_ah,tensione_v,n_celle,data_install,ubicazione,soc_low,soc_high,note FROM batterie WHERE id=?",(bid,))
    r = cur.fetchone()
    if not r: return None
    keys = ["id","tipo","marca","modello","seriale","capacita_ah","tensione_v","n_celle","data_install","ubicazione","soc_low","soc_high","note"]
    return dict(zip(keys, r))

def batt_upsert(conn, rec: dict):
    # upsert manuale
    if batt_get(conn, rec["id"]) is None:
        conn.execute("""INSERT INTO batterie(id,tipo,marca,modello,seriale,capacita_ah,tensione_v,n_celle,data_install,ubicazione,soc_low,soc_high,note)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (rec.get("id"), rec.get("tipo"), rec.get("marca"), rec.get("modello"), rec.get("seriale"),
                      rec.get("capacita_ah"), rec.get("tensione_v"), rec.get("n_celle"),
                      rec.get("data_install"), rec.get("ubicazione"), rec.get("soc_low"), rec.get("soc_high"),
                      rec.get("note")))
    else:
        conn.execute("""UPDATE batterie SET tipo=?,marca=?,modello=?,seriale=?,capacita_ah=?,tensione_v=?,n_celle=?,
                        data_install=?,ubicazione=?,soc_low=?,soc_high=?,note=? WHERE id=?""",
                     (rec.get("tipo"), rec.get("marca"), rec.get("modello"), rec.get("seriale"),
                      rec.get("capacita_ah"), rec.get("tensione_v"), rec.get("n_celle"),
                      rec.get("data_install"), rec.get("ubicazione"), rec.get("soc_low"), rec.get("soc_high"),
                      rec.get("note"), rec.get("id")))
    conn.commit(); return True

def batt_delete(conn, bid: str):
    conn.execute("DELETE FROM batterie WHERE id=?", (bid,)); conn.commit()

def batt_list(conn, tipo=None):
    if tipo in ("PB","MB"):
        cur = conn.execute("SELECT id FROM batterie WHERE tipo=? ORDER BY id", (tipo,))
    else:
        cur = conn.execute("SELECT id FROM batterie ORDER BY id")
    return [r[0] for r in cur.fetchall()]

# -------- Manutenzioni --------
def maint_list(conn, bid: str):
    cur = conn.execute("SELECT id, ts, tipo, descr FROM manutenzioni WHERE bid=? ORDER BY ts DESC", (bid,))
    return cur.fetchall()

def maint_add(conn, bid: str, ts: str, tipo: str, descr: str):
    conn.execute("INSERT INTO manutenzioni(bid, ts, tipo, descr) VALUES(?,?,?,?)", (bid, ts, tipo, descr))
    conn.commit()

def maint_delete(conn, mid: int):
    conn.execute("DELETE FROM manutenzioni WHERE id=?", (mid,)); conn.commit()
