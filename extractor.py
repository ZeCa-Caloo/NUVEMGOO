
import io
import os
import json
import zipfile
import pandas as pd
from bs4 import BeautifulSoup


# ==========================
# Definições gerais
# ==========================
TARGETS = [
    "AccessLogActivity.AggregatedActivities",
    "Contacts.Contacts",
    "Drive.DriveFiles",
    "DriveMobileBackups.Backup",
    "GoogleAccount.SubscriberInfo",
    "GooglePhotos.PhotoResourceLegal",
    "Maps.AliasedPlacesResource",
    "MyActivity.MyActivity",
]

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".webp"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
AUDIO_EXT = {".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac"}
PDF_EXT   = {".pdf"}
DOCX_EXT  = {".docx", ".doc"}
TABLE_EXT = {".csv", ".tsv"}
JSON_EXT  = {".json"}
HTML_EXT  = {".html", ".htm"}

# Conjunto final permitido para PASTA (sem JSON)
ALLOWED_LOCAL_EXT = (
    IMAGE_EXT | VIDEO_EXT | AUDIO_EXT | PDF_EXT | DOCX_EXT
)


# ==========================
# Funções utilitárias
# ==========================
def _to_unix_lower(s: str) -> str:
    """Normaliza separador, remove NBSP, colapsa espaços e aplica lowercase."""
    s = s.replace("\\", "/")
    s = s.replace("\u00A0", " ")
    while "  " in s:
        s = s.replace("  ", " ")
    return s.lower()


def _ext(name: str) -> str:
    name = name.lower()
    i = name.rfind(".")
    return name[i:] if i != -1 else ""


def matches_target(zip_path: str):
    """
    Detecta a qual target o caminho pertence, de forma tolerante.
    Casa se o nome do target aparecer em qualquer parte do caminho.
    """
    p_low = _to_unix_lower(zip_path)
    for t in TARGETS:
        t_low = t.lower()
        if (
            f"/{t_low}/" in p_low
            or p_low.endswith("/" + t_low)
            or p_low.split("/")[-1].startswith(t_low)
            or ("/" + t_low) in p_low
            or t_low in p_low
        ):
            return t
    return None


def allowed_member(target: str, zip_path: str) -> bool:
    """
    Regras de subpastas por target (flexíveis).
    Para GooglePhotos.PhotoResourceLegal, aceite mídias em caminhos comuns do Takeout:
    Photos/Fotos, Screenshots/Capturas de tela, Videos/Vídeos, Audio/Áudio, Documents/Documentos, PDF, etc.
    """
    if target != "GooglePhotos.PhotoResourceLegal":
        return True

    p_low = _to_unix_lower(zip_path)
    try:
        after = p_low.split(target.lower(), 1)[1]
    except Exception:
        after = p_low

    keywords = (
        "/photos/", "/fotos/",
        "/screenshots/", "/capturas de tela/",
        "/video/", "/videos/", "/vídeos/",
        "/audio/", "/audios/", "/áudio/",
        "/documents/", "/documentos/",
        "/pdf/", ".pdf",
        "/word/", "/doc/", "/docs/"
    )
    return any(k in after for k in keywords)


# ==========================
# Manipulação ZIP
# ==========================
def index_zip(file_bytes: bytes):
    """Cria índice dos arquivos dentro do ZIP."""
    zf = zipfile.ZipFile(io.BytesIO(file_bytes))
    members = zf.namelist()
    index = {}
    for m in members:
        if m.endswith("/"):
            continue
        tgt = matches_target(m)
        if not tgt:
            continue
        if not allowed_member(tgt, m):
            continue
        # Ignora JSON no ZIP também
        ext = _ext(m)
        if ext and ext in JSON_EXT:
            continue
        index.setdefault(tgt, []).append(m)
    return zf, index


def read_member(zf: zipfile.ZipFile, member: str) -> bytes:
    with zf.open(member) as f:
        return f.read()


# ==========================
# Manipulação PASTA LOCAL
# ==========================
class _DirAccessor:
    """Permite acessar arquivos locais como se fosse um zipfile."""

    def __init__(self, root):
        self.root = os.path.abspath(root)

    def open(self, path):
        full = os.path.join(self.root, path)
        return open(full, "rb")

    def read(self, path):
        full = os.path.join(self.root, path)
        with open(full, "rb") as f:
            return f.read()

    def list_members(self):
        members = []
        for root, _, files in os.walk(self.root):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), self.root)
                rel = rel.replace("\\", "/")
                members.append(rel)
        return members


def index_folder(root_folder: str):
    """
    Indexa uma pasta local. Primeiro tenta o modo 'alvo' (usando matches_target).
    Se nada for encontrado, cai para um modo 'smart' que apenas coleta arquivos
    com extensões permitidas (sem depender do nome do target).
    """
    accessor = _DirAccessor(root_folder)
    members = accessor.list_members()

    # --------- Modo 1: por alvo (como antes) ----------
    index = {}
    for m in members:
        tgt = matches_target(m)
        if not tgt:
            continue
        if not allowed_member(tgt, m):
            continue
        ext = _ext(m)
        if ext and ext in ALLOWED_LOCAL_EXT:
            index.setdefault(tgt, []).append(m)

    if index:
        return accessor, index

    # --------- Fallback: Modo 2 'smart' (sem depender do target) ----------
    smart = []
    for m in members:
        ext = _ext(m)
        if ext and ext in ALLOWED_LOCAL_EXT:
            smart.append(m)

    if not smart:
        return accessor, {}

    index = {"LocalFolder": smart}
    return accessor, index


# ==========================
# Parser de conteúdo
# ==========================
def parse_content(filename: str, content: bytes):
    """Retorna (kind, obj) para visualização."""
    ext = _ext(filename)

    if ext in IMAGE_EXT: return "image", content
    if ext in VIDEO_EXT: return "video", content
    if ext in AUDIO_EXT: return "audio", content
    if ext in PDF_EXT:   return "pdf", content
    if ext in DOCX_EXT:  return "docx", content

    if ext in TABLE_EXT:
        sep = "," if ext == ".csv" else "\t"
        return "table", pd.read_csv(io.BytesIO(content), sep=sep)

    if ext in JSON_EXT:
        try:
            obj = json.loads(content.decode("utf-8", errors="ignore"))
        except Exception:
            lines = [json.loads(l) for l in content.decode("utf-8", errors="ignore").splitlines() if l.strip()]
            obj = lines
        return "json", obj

    if ext in HTML_EXT:
        soup = BeautifulSoup(content, "html.parser")
        table = soup.find("table")
        if table is not None:
            df = pd.read_html(io.StringIO(str(table)))[0]
            return "table_html", df
        return "html", soup.prettify()

    try:
        text = content.decode("utf-8")
        return "text", text
    except UnicodeDecodeError:
        return "binary", content
