# media_utils.py
import io, os, shutil, subprocess, tempfile, sys
from typing import Tuple, Optional
from functools import lru_cache

from PIL import Image
import pillow_heif   # habilita HEIC/HEIF no Pillow
import tifffile as tiff

try:
    import magic  # python-magic(-bin)
except Exception:
    magic = None

# ---------- PATH do FFmpeg ----------
@lru_cache(maxsize=1)
def ffmpeg_bins() -> Tuple[str, str]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    # tenta vendor local
    if not ffmpeg or not ffprobe:
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), "bin", "ffmpeg"))
        cand_ffmpeg = os.path.join(root, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        cand_ffprobe = os.path.join(root, "ffprobe.exe" if os.name == "nt" else "ffprobe")
        if os.path.exists(cand_ffmpeg) and os.path.exists(cand_ffprobe):
            ffmpeg, ffprobe = cand_ffmpeg, cand_ffprobe
    if not ffmpeg or not ffprobe:
        raise RuntimeError("FFmpeg/FFprobe não encontrados. Coloque-os em ./bin/ffmpeg/ ou no PATH.")
    return ffmpeg, ffprobe

# ---------- MIME helper ----------
def sniff_mime(data: bytes, fallback_ext: Optional[str] = None) -> str:
    if magic:
        try:
            return magic.from_buffer(data, mime=True)  # ex.: 'video/mp4'
        except Exception:
            pass
    # fallback leve por extensão
    if fallback_ext:
        ext = fallback_ext.lower()
        if ext.endswith(".mp4"): return "video/mp4"
        if ext.endswith(".webm"): return "video/webm"
        if ext.endswith(".mkv"): return "video/x-matroska"
        if ext.endswith(".mp3"): return "audio/mpeg"
        if ext.endswith(".m4a"): return "audio/mp4"
        if ext.endswith(".wav"): return "audio/wav"
        if ext.endswith(".ogg") or ext.endswith(".oga"): return "audio/ogg"
        if ext.endswith(".pdf"): return "application/pdf"
        if ext.endswith(".docx"): return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        if ext.endswith(".tif") or ext.endswith(".tiff"): return "image/tiff"
        if ext.endswith(".heic") or ext.endswith(".heif"): return "image/heif"
    return "application/octet-stream"

# ---------- Imagem: normaliza e abre HEIC/TIFF ----------
def ensure_image_png(data: bytes) -> bytes:
    """
    Garante imagem PNG (abre JPEG/PNG/TIFF/HEIC).
    """
    # Pillow com pillow-heif e tifffile lidam com quase tudo
    im = Image.open(io.BytesIO(data))
    # se for multipage tiff, pega a primeira
    try:
        im.seek(0)
    except Exception:
        pass
    out = io.BytesIO()
    im.convert("RGBA").save(out, format="PNG", optimize=True)
    return out.getvalue()

# ---------- Vídeo: transcoder para MP4 (H.264/AAC) ----------
def ensure_video_mp4_h264_aac(data: bytes) -> bytes:
    """
    Converte qualquer vídeo para MP4 (H.264 + AAC), compatível com player HTML5.
    """
    ffmpeg, ffprobe = ffmpeg_bins()
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.bin")
        dst = os.path.join(td, "out.mp4")
        with open(src, "wb") as f: f.write(data)
        # -movflags faststart melhora streaming
        cmd = [ffmpeg, "-y", "-i", src,
               "-vcodec", "libx264", "-preset", "veryfast", "-profile:v", "high", "-pix_fmt", "yuv420p",
               "-acodec", "aac", "-b:a", "128k",
               "-movflags", "faststart",
               dst]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return open(dst, "rb").read()

# ---------- Áudio: transcoder para MP3 ----------
def ensure_audio_mp3(data: bytes) -> bytes:
    """
    Converte qualquer áudio para MP3 (CBR 128 kbps), compatível com player HTML5.
    """
    ffmpeg, _ = ffmpeg_bins()
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "in.bin")
        dst = os.path.join(td, "out.mp3")
        with open(src, "wb") as f: f.write(data)
        cmd = [ffmpeg, "-y", "-i", src, "-codec:a", "libmp3lame", "-b:a", "128k", dst]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return open(dst, "rb").read()

# ---------- DOCX → PDF ----------
def docx_to_pdf_bytes(docx_bytes: bytes) -> Optional[bytes]:
    """
    Converte DOCX para PDF e retorna bytes. 
    Windows: usa docx2pdf (MS Word). 
    Linux/macOS: tenta LibreOffice (soffice) headless.
    """
    with tempfile.TemporaryDirectory() as td:
        docx_path = os.path.join(td, "in.docx")
        pdf_path  = os.path.join(td, "out.pdf")
        with open(docx_path, "wb") as f: f.write(docx_bytes)

        if sys.platform.startswith("win"):
            try:
                from docx2pdf import convert
                convert(docx_path, pdf_path)
                return open(pdf_path, "rb").read()
            except Exception:
                return None
        else:
            soffice = shutil.which("soffice") or shutil.which("libreoffice")
            if not soffice:
                return None
            cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", td, docx_path]
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            # LibreOffice gera in.pdf => in.pdf (mesmo nome)
            out_pdf = os.path.join(td, "in.pdf")
            if os.path.exists(out_pdf):
                return open(out_pdf, "rb").read()
            return None
