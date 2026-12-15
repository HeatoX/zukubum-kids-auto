"""
Cola de Producción Persistente (SQLite WAL) + Autolimpieza de Temporales.
Permite encolar múltiples canciones, recopilaciones, doblajes y subidas a YouTube
("Modo Fábrica Nocturna") con recuperación automática ante reinicios de Windows.
"""
import json
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from . import datos as D

DB_PATH = D.ROOT / "estudio_jobs.db"


def _conn():
    c = sqlite3.connect(str(DB_PATH), timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL;")
    return c


def init_db():
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_type TEXT NOT NULL,
                title TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                progress INTEGER NOT NULL DEFAULT 0,
                detail TEXT DEFAULT '',
                result_json TEXT DEFAULT '',
                error TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        # Recuperación ante reinicio/corte de luz: devolver jobs 'running' a 'pending'
        c.execute(
            "UPDATE jobs SET status='pending', detail='Reanudado tras reinicio del servidor', updated_at=? WHERE status='running'",
            (D.now(),),
        )
        c.commit()


def cleanup_temp_dirs() -> dict:
    """Elimina carpetas _tmp_* huérfanas en 06_SALIDA_KIDS y carpetas de lanzamientos vacías (0 archivos)."""
    freed = 0
    removed = []
    if D.SALIDA.exists():
        for d in list(D.SALIDA.iterdir()):
            if d.is_dir() and d.name.startswith("_tmp"):
                sz = sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
                try:
                    shutil.rmtree(d, ignore_errors=True)
                    freed += sz
                    removed.append(d.name)
                except Exception:
                    pass
    if D.VIDEOS_PARA_SUBIR.exists():
        for d in list(D.VIDEOS_PARA_SUBIR.iterdir()):
            if d.is_dir() and d.name not in ("IMAGENES", "BRANDING_CANAL_YOUTUBE_KIDS") and "011" not in d.name:
                if not any(d.iterdir()):
                    try:
                        shutil.rmtree(d, ignore_errors=True)
                        removed.append(f"empty:{d.name}")
                    except Exception:
                        pass
    return {"removed_dirs": removed, "count": len(removed), "freed_mb": round(freed / (1024 * 1024), 2)}


class JobQueueManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._handlers = {}
        self._worker_started = False
        self._stop_event = threading.Event()
        init_db()

    def register_handler(self, job_type: str, fn):
        self._handlers[job_type] = fn

    def enqueue(self, job_type: str, title: str, payload: dict) -> dict:
        now = D.now()
        with self._lock, _conn() as c:
            cur = c.execute(
                """
                INSERT INTO jobs (job_type, title, payload_json, status, progress, detail, created_at, updated_at)
                VALUES (?, ?, ?, 'pending', 0, 'En cola de producción', ?, ?)
                """,
                (job_type, title, json.dumps(payload, ensure_ascii=False), now, now),
            )
            job_id = cur.lastrowid
            c.commit()
        self.ensure_worker()
        return self.get_job(job_id)

    def get_job(self, job_id: int) -> dict:
        with _conn() as c:
            row = c.execute("SELECT * FROM jobs WHERE id=?", (int(job_id),)).fetchone()
            return self._row_to_dict(row) if row else {}

    def list_jobs(self, limit: int = 40) -> list:
        with _conn() as c:
            rows = c.execute(
                "SELECT * FROM jobs ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
            return [self._row_to_dict(r) for r in rows]

    def cancel_job(self, job_id: int) -> bool:
        with self._lock, _conn() as c:
            cur = c.execute(
                "UPDATE jobs SET status='cancelled', detail='Cancelado por el usuario', updated_at=? WHERE id=? AND status IN ('pending','running')",
                (D.now(), int(job_id)),
            )
            c.commit()
            return cur.rowcount > 0

    def clear_finished(self) -> int:
        with self._lock, _conn() as c:
            cur = c.execute("DELETE FROM jobs WHERE status IN ('done','failed','cancelled')")
            c.commit()
            return cur.rowcount

    def update_progress(self, job_id: int, progress: int, detail: str = ""):
        with _conn() as c:
            c.execute(
                "UPDATE jobs SET progress=?, detail=?, updated_at=? WHERE id=?",
                (int(max(0, min(100, progress))), str(detail)[:300], D.now(), int(job_id)),
            )
            c.commit()

    def _row_to_dict(self, row) -> dict:
        d = dict(row)
        try:
            d["payload"] = json.loads(d.get("payload_json") or "{}")
        except Exception:
            d["payload"] = {}
        try:
            d["result"] = json.loads(d.get("result_json") or "{}") if d.get("result_json") else None
        except Exception:
            d["result"] = None
        d.pop("payload_json", None)
        d.pop("result_json", None)
        return d

    def ensure_worker(self):
        with self._lock:
            if self._worker_started:
                return
            self._worker_started = True
            t = threading.Thread(target=self._loop, name="EstudioJobQueueWorker", daemon=True)
            t.start()

    def _loop(self):
        while not self._stop_event.is_set():
            job = None
            with self._lock, _conn() as c:
                row = c.execute(
                    "SELECT * FROM jobs WHERE status='pending' ORDER BY id ASC LIMIT 1"
                ).fetchone()
                if row:
                    job = self._row_to_dict(row)
                    c.execute(
                        "UPDATE jobs SET status='running', progress=2, detail='Iniciando tarea…', updated_at=? WHERE id=?",
                        (D.now(), job["id"]),
                    )
                    c.commit()
            if not job:
                time.sleep(2.5)
                continue

            handler = self._handlers.get(job["job_type"])
            if not handler:
                with _conn() as c:
                    c.execute(
                        "UPDATE jobs SET status='failed', error=?, updated_at=? WHERE id=?",
                        (f"Tipo de tarea desconocido: {job['job_type']}", D.now(), job["id"]),
                    )
                    c.commit()
                continue

            try:
                res = handler(job["payload"], lambda pct, msg: self.update_progress(job["id"], pct, msg))
                with _conn() as c:
                    c.execute(
                        "UPDATE jobs SET status='done', progress=100, detail='Completado con éxito', result_json=?, updated_at=? WHERE id=?",
                        (json.dumps(res or {}, ensure_ascii=False, default=str), D.now(), job["id"]),
                    )
                    c.commit()
            except Exception as e:
                with _conn() as c:
                    c.execute(
                        "UPDATE jobs SET status='failed', detail='Error en producción', error=?, updated_at=? WHERE id=?",
                        (str(e)[:600], D.now(), job["id"]),
                    )
                    c.commit()


QUEUE_MANAGER = JobQueueManager()
