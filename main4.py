import os
import io
import base64
import hashlib
import zipfile
from datetime import datetime

import streamlit as st
from PIL import Image, ImageDraw, ImageFont

from media_utils import (
    ensure_image_png,
    ensure_video_mp4_h264_aac,
    ensure_audio_mp3,
    docx_to_pdf_bytes,
)

from extractor import index_folder, read_member, parse_content
from pdf_generator import make_pdf


# =========================================
# Utilidades de seleção local
# =========================================
def pick_directory():
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as e:
        st.sidebar.error(f"Erro ao importar tkinter: {e}")
        return ""

    try:
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes("-topmost", 1)
        folder = filedialog.askdirectory(title="Selecionar pasta")
        try:
            root.destroy()
        except Exception:
            pass
        return folder or ""
    except Exception as e:
        st.sidebar.error(f"Erro ao abrir seletor de pasta: {e}")
        return ""


def pick_zip_file():
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as e:
        st.sidebar.error(f"Erro ao importar tkinter: {e}")
        return ""

    try:
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes("-topmost", 1)
        file_path = filedialog.askopenfilename(
            title="Selecionar arquivo ZIP",
            filetypes=[("Arquivos ZIP", "*.zip")]
        )
        try:
            root.destroy()
        except Exception:
            pass
        return file_path or ""
    except Exception as e:
        st.sidebar.error(f"Erro ao abrir seletor de arquivo ZIP: {e}")
        return ""


# =========================================
# Indexação de ZIP local grande
# =========================================
def index_zip_local(zip_path: str):
    """
    Abre ZIP direto do disco, sem upload pelo navegador.
    Retorna um ZipFile compatível com read_member().
    """
    zf = zipfile.ZipFile(zip_path, "r")
    names = zf.namelist()

    valid_exts = {
        ".jpg", ".jpeg", ".png", ".webp", ".heic", ".tiff", ".bmp",
        ".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v",
        ".mp3", ".wav", ".m4a", ".aac", ".ogg",
        ".pdf", ".docx", ".txt", ".json", ".html", ".csv", ".xlsx", ".gif", ".heif", ".3gp", ".flv", ".mts"
    }

    images = []
    videos = []
    audios = []
    docs = []
    others = []

    for name in names:
        if name.endswith("/"):
            continue

        name_lower = name.lower()

        # 🔥 DETECÇÃO FLEXÍVEL (resolve seu problema)
        if any(x in name_lower for x in [".jpg", ".jpeg", ".png", ".webp", ".heic", ".tiff", ".bmp"]):
            images.append(name)

        elif any(x in name_lower for x in [".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".3gp", ".flv", ".mts"]):
            videos.append(name)

        elif any(x in name_lower for x in [".mp3", ".wav", ".m4a", ".aac", ".ogg"]):
            audios.append(name)

        elif any(x in name_lower for x in [".pdf", ".docx", ".txt", ".json", ".html", ".csv", ".xlsx"]):
            docs.append(name)

        else:
            others.append(name)

    index = {}
    if images:
        index["Fotos"] = sorted(images)
    if videos:
        index["Vídeos"] = sorted(videos)
    if audios:
        index["Áudios"] = sorted(audios)
    if docs:
        index["Documentos"] = sorted(docs)
    if others:
        index["Outros"] = sorted(others)

    return zf, index


# =========================================
# Thumb / ícones
# =========================================
@st.cache_data(show_spinner=False)
def make_thumb_png(image_bytes: bytes, size=(190, 190)) -> bytes:
    im = Image.open(io.BytesIO(image_bytes))
    im.thumbnail(size)
    bg = Image.new("RGB", size, (245, 245, 245))
    x = (size[0] - im.size[0]) // 2
    y = (size[1] - im.size[1]) // 2
    bg.paste(im, (x, y))
    buf = io.BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


@st.cache_data(show_spinner=False)
def make_icon_png(kind: str, size=(190, 190)) -> bytes:
    label_map = {
        "video": "VIDEO",
        "audio": "AUDIO",
        "pdf": "PDF",
        "docx": "DOCX",
        "file": "ARQ",
    }
    label = label_map.get(kind, "ARQ")

    bg = Image.new("RGB", size, (245, 245, 245))
    draw = ImageDraw.Draw(bg)

    draw.rounded_rectangle(
        [2, 2, size[0] - 3, size[1] - 3],
        radius=14,
        outline=(220, 220, 220),
        width=2
    )

    if kind == "video":
        draw.polygon([(70, 65), (130, 95), (70, 125)], fill=(200, 200, 200))

    if kind == "audio":
        draw.line([(90, 70), (90, 120)], fill=(200, 200, 200), width=8)
        draw.arc([(100, 70), (140, 120)], start=300, end=60, fill=(200, 200, 200), width=4)

    if kind in {"pdf", "docx"}:
        draw.rectangle([(60, 55), (130, 125)], outline=(200, 200, 200), width=3)
        draw.line([(60, 80), (130, 80)], fill=(200, 200, 200), width=3)
        draw.line([(60, 100), (130, 100)], fill=(200, 200, 200), width=3)

    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        ((size[0] - tw) // 2, size[1] - th - 18),
        label,
        fill=(120, 120, 120),
        font=font
    )

    buf = io.BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("utf-8")


@st.cache_data(show_spinner=False)
def _video_websafe(b: bytes) -> bytes:
    return ensure_video_mp4_h264_aac(b)


@st.cache_data(show_spinner=False)
def _audio_websafe(b: bytes) -> bytes:
    return ensure_audio_mp3(b)


# =========================================
# Configuração
# =========================================
st.set_page_config(page_title="Soluções Inteligentes - Extrator", layout="wide")
st.sidebar.header("💡 SOLUÇÕES INTELIGENTES")
st.sidebar.caption("Selecione a fonte, visualize/extraia e gere relatório PDF.")

# =========================================
# Fonte de dados (ZIP local | Pasta local)
# =========================================
source_mode = st.sidebar.radio(
    "Fonte de dados",
    ["Arquivo ZIP local", "Pasta local (não-zip)"]
)

accessor, index = None, {}
zip_path = ""
folder_path = ""

if source_mode == "Arquivo ZIP local":
    if "local_zip_path" not in st.session_state:
        st.session_state.local_zip_path = ""

    st.sidebar.subheader("Seleção de arquivo ZIP")

    if st.sidebar.button("🗜️ Procurar arquivo ZIP…"):
        chosen = pick_zip_file()
        if chosen:
            st.session_state.local_zip_path = chosen

    zip_path = st.sidebar.text_input(
        "Caminho do arquivo ZIP",
        value=st.session_state.local_zip_path,
        placeholder=r"D:\Arquivos\google_photos.zip"
    )
    st.session_state.local_zip_path = zip_path

    if not zip_path:
        st.sidebar.info("⬅️ Selecione ou digite o caminho completo do arquivo ZIP.")
        st.stop()

    if not os.path.isfile(zip_path):
        st.sidebar.error(f"Arquivo ZIP não encontrado: {zip_path}")
        st.stop()

    st.sidebar.success(f"ZIP selecionado:\n{zip_path}")

    try:
        accessor, index = index_zip_local(zip_path)
    except Exception as e:
        st.error(f"Erro ao abrir/indexar o ZIP: {e}")
        st.stop()

else:
    if "local_folder" not in st.session_state:
        st.session_state.local_folder = ""

    st.sidebar.subheader("Seleção de pasta local")

    if st.sidebar.button("📂 Procurar pasta…"):
        chosen = pick_directory()
        if chosen:
            st.session_state.local_folder = chosen

    folder_path = st.sidebar.text_input(
        "Caminho da pasta",
        value=st.session_state.local_folder,
        placeholder=r"D:\TESTE APP\Photos"
    )
    st.session_state.local_folder = folder_path

    if not folder_path:
        st.sidebar.info("⬅️ Selecione ou digite o caminho completo da pasta.")
        st.stop()

    if not os.path.isdir(folder_path):
        st.sidebar.error(f"Pasta inválida ou inacessível: {folder_path}")
        st.stop()

    st.sidebar.success(f"Pasta selecionada:\n{folder_path}")

    try:
        accessor, index = index_folder(folder_path)
    except Exception as e:
        st.error(f"Erro ao indexar a pasta: {e}")
        st.stop()

if not index:
    if source_mode == "Arquivo ZIP local":
        st.warning("O ZIP foi aberto, mas nenhum arquivo compatível foi localizado.")
        st.info("Verifique se o ZIP contém imagens, vídeos, áudios, PDFs, DOCX, TXT, JSON, HTML, CSV ou XLSX.")
    else:
        st.warning("Nenhum arquivo correspondente aos critérios foi encontrado na pasta.")
    st.stop()

# =========================================
# Chave única da fonte
# =========================================
if source_mode == "Arquivo ZIP local":
    source_key = f"zipfile_{zip_path}_{os.path.getsize(zip_path)}_{os.path.getmtime(zip_path)}"
else:
    source_key = f"folder_{folder_path}"

# =========================================
# Cache em memória por fonte carregada
# =========================================
if "media_cache_source" not in st.session_state:
    st.session_state.media_cache_source = None

if st.session_state.media_cache_source != source_key:
    st.session_state.media_cache_source = source_key
    st.session_state.member_raw_cache = {}
    st.session_state.member_parsed_cache = {}
    st.session_state.member_thumb_cache = {}
    st.session_state.member_kind_cache = {}
    st.session_state.member_image_cache = {}
    st.session_state.member_video_cache = {}
    st.session_state.member_audio_cache = {}
    st.session_state.member_docx_pdf_cache = {}
    st.session_state.selected_member = None


def get_member_raw_cached(member_path: str):
    cache = st.session_state.member_raw_cache
    if member_path not in cache:
        cache[member_path] = read_member(accessor, member_path)
    return cache[member_path]


def get_member_parsed_cached(member_path: str):
    cache = st.session_state.member_parsed_cache
    if member_path not in cache:
        raw = get_member_raw_cached(member_path)
        cache[member_path] = parse_content(member_path, raw)
    return cache[member_path]


def get_member_kind_cached(member_path: str) -> str:
    cache = st.session_state.member_kind_cache
    if member_path not in cache:
        cache[member_path] = get_member_parsed_cached(member_path)[0]
    return cache[member_path]


def get_image_display_cached(member_path: str) -> bytes:
    cache = st.session_state.member_image_cache
    if member_path not in cache:
        _, obj = get_member_parsed_cached(member_path)
        cache[member_path] = ensure_image_png(obj)
    return cache[member_path]


def get_video_display_cached(member_path: str) -> bytes:
    cache = st.session_state.member_video_cache
    if member_path not in cache:
        _, obj = get_member_parsed_cached(member_path)
        if ".mp4" in member_path.lower():
            cache[member_path] = obj
        else:
            cache[member_path] = _video_websafe(obj)
    return cache[member_path]


def get_audio_display_cached(member_path: str) -> bytes:
    cache = st.session_state.member_audio_cache
    if member_path not in cache:
        _, obj = get_member_parsed_cached(member_path)
        if member_path.lower().endswith(".mp3"):
            cache[member_path] = obj
        else:
            cache[member_path] = _audio_websafe(obj)
    return cache[member_path]


def get_docx_pdf_cached(member_path: str):
    cache = st.session_state.member_docx_pdf_cache
    if member_path not in cache:
        _, obj = get_member_parsed_cached(member_path)
        cache[member_path] = docx_to_pdf_bytes(obj)
    return cache[member_path]


def render_thumb(member_path: str) -> tuple[bytes, str]:
    thumb_cache = st.session_state.member_thumb_cache
    if member_path in thumb_cache:
        return thumb_cache[member_path]

    kind, obj = get_member_parsed_cached(member_path)

    if kind == "image":
        safe_png = get_image_display_cached(member_path)
        thumb = make_thumb_png(safe_png)
    elif kind in {"video", "audio", "pdf", "docx"}:
        thumb = make_icon_png(kind)
    else:
        thumb = make_icon_png("file")

    thumb_cache[member_path] = (thumb, kind)
    return thumb_cache[member_path]


# =========================================
# Seletor de grupo
# =========================================
available_targets = list(index.keys())
st.sidebar.subheader("Arquivos disponíveis")
selected_target = st.sidebar.radio("Escolha um grupo", available_targets, label_visibility="collapsed")
members = index[selected_target]

# =========================================
# Seleção para PDF
# =========================================
pdf_candidates = []
for m in members:
    k = get_member_kind_cached(m)
    if k in {"text", "json", "table", "table_html", "html"}:
        pdf_candidates.append(m)

st.sidebar.subheader("Adicionar ao relatório em PDF")
pdf_selection = st.sidebar.multiselect(
    "Escolha arquivos (múltiplos) para incluir",
    options=pdf_candidates,
    format_func=lambda m: os.path.basename(m),
)

if st.sidebar.button("🧾 Gerar relatório em PDF"):
    if not pdf_selection:
        st.sidebar.error("Selecione ao menos um arquivo textual/tabela para o PDF.")
    else:
        sections, items = [], []
        for m in pdf_selection:
            kind, obj = get_member_parsed_cached(m)
            items.append((os.path.basename(m), kind, obj))

        sections.append((selected_target, items))
        pdf_bytes = make_pdf(sections, datetime.now())

        st.sidebar.download_button(
            "⬇️ Baixar PDF",
            data=pdf_bytes,
            file_name=f"relatorio_extracao_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            mime="application/pdf",
        )

# =========================================
# VIEWER NO TOPO
# =========================================
sel = st.session_state.get("selected_member")
if sel:
    try:
        raw = get_member_raw_cached(sel)
        kind, obj = get_member_parsed_cached(sel)
        name = os.path.basename(sel)

        st.markdown("## Visualização")
        st.subheader(f"Arquivo: {name}")

        if kind == "image":
            safe_png = get_image_display_cached(sel)
            col1, col2, col3 = st.columns([2, 2, 1])
            with col2:
                st.image(safe_png, width=250)

        elif kind == "video":
            with st.spinner("Preparando vídeo..."):
                data = get_video_display_cached(sel)

            video_b64 = base64.b64encode(data).decode()
            st.markdown(
                f"""
                <div style="display:flex; justify-content:center;">
                    <video width="300" controls>
                        <source src="data:video/mp4;base64,{video_b64}" type="video/mp4">
                    </video>
                </div>
                """,
                unsafe_allow_html=True,
            )

        elif kind == "audio":
            with st.spinner("Preparando áudio..."):
                data = get_audio_display_cached(sel)

            col1, col2, col3 = st.columns([2, 2, 1])
            with col2:
                st.audio(io.BytesIO(data))

        elif kind == "pdf":
            st.components.v1.html(
                f'<iframe src="data:application/pdf;base64,{b64(obj)}" width="100%" height="780" style="border:0;"></iframe>',
                height=800,
            )

        elif kind == "docx":
            with st.spinner("Preparando documento..."):
                pdf_bytes = get_docx_pdf_cached(sel)

            if pdf_bytes:
                st.components.v1.html(
                    f'<iframe src="data:application/pdf;base64,{b64(pdf_bytes)}" width="100%" height="780" style="border:0;"></iframe>',
                    height=800,
                )
            else:
                st.info("Arquivo Word: baixe para abrir no editor.")
                st.download_button("⬇️ Baixar", data=obj, file_name=name)

        elif kind == "table":
            st.dataframe(obj, use_container_width=True)

        elif kind in {"json", "html", "table_html", "text"}:
            st.code(str(obj)[:100000])

        else:
            st.download_button("⬇️ Baixar arquivo", data=raw, file_name=name)

        if st.button("Fechar visualização"):
            st.session_state.selected_member = None
            st.rerun()

        st.markdown("---")

    except Exception as e:
        st.warning(f"Não foi possível exibir o item selecionado: {e}")


@st.dialog("Visualização", width="small")
def abrir_modal_midia(member_path: str):
    try:
        # 🔥 CSS AQUI (logo no início)
        st.markdown("""
        <style>
        video {
            max-height: 350px !important;
        }
        img {
            max-height: 350px !important;
            object-fit: contain;
        }
        </style>
        """, unsafe_allow_html=True)

        raw = get_member_raw_cached(member_path)
        kind, obj = get_member_parsed_cached(member_path)
        name = os.path.basename(member_path)

        st.subheader(name)

        if kind == "image":
            st.markdown("""
            <style>
            img {
                max-height: 80vh !important;
                object-fit: contain !important;
            }
            </style>
            """, unsafe_allow_html=True)

            safe_png = get_image_display_cached(member_path)
            st.image(safe_png, use_container_width=True)

        elif kind == "video":
            with st.spinner("Preparando vídeo..."):
                data = get_video_display_cached(member_path)
            st.video(data, start_time=0)

        elif kind == "audio":
            with st.spinner("Preparando áudio..."):
                data = get_audio_display_cached(member_path)
            st.audio(data)

        elif kind == "pdf":
            st.components.v1.html(
                f'<iframe src="data:application/pdf;base64,{b64(obj)}" width="100%" height="700" style="border:0;"></iframe>',
                height=720,
            )

        elif kind == "docx":
            with st.spinner("Preparando documento..."):
                pdf_bytes = get_docx_pdf_cached(member_path)

            if pdf_bytes:
                st.components.v1.html(
                    f'<iframe src="data:application/pdf;base64,{b64(pdf_bytes)}" width="100%" height="700" style="border:0;"></iframe>',
                    height=720,
                )
            else:
                st.download_button("Baixar arquivo", data=obj, file_name=name)

        elif kind == "table":
            st.dataframe(obj, use_container_width=True)

        elif kind in {"json", "html", "table_html", "text"}:
            st.code(str(obj)[:100000])

        else:
            st.download_button("Baixar arquivo", data=raw, file_name=name)

        if st.button("Fechar", key=f"fechar_modal_{hash(member_path)}"):
            st.rerun()

    except Exception as e:
        st.error(f"Não foi possível abrir o arquivo: {e}")


# =========================================
# GALERIA
# =========================================
st.markdown(f"## {selected_target or 'Arquivos'}")
st.caption("Clique em uma miniatura para visualizar o conteúdo em tela.")

PAGE_SIZE = st.sidebar.number_input("Itens por página", min_value=1, max_value=600, value=600, step=12)
pages = max(1, (len(members) + PAGE_SIZE - 1) // PAGE_SIZE)
page = st.sidebar.slider("Página", 1, pages, 1) if pages > 1 else 1

start = (page - 1) * PAGE_SIZE
page_members = members[start:start + PAGE_SIZE]

for i in range(0, len(page_members), 6):
    cols = st.columns(6, gap="small")
    for j, col in enumerate(cols):
        k = i + j
        if k >= len(page_members):
            break

        m = page_members[k]
        name = os.path.basename(m)

        with col:
            thumb_bytes, kind = render_thumb(m)
            st.image(thumb_bytes, caption=None, use_container_width=False)
            st.markdown(
                f'<div style="font-size:12px; line-height:1.25; height:32px; overflow:hidden">{name}</div>',
                unsafe_allow_html=True
            )

            if st.button("🔎 Abrir", key=f"open_{k}_{hash(m)}"):
                abrir_modal_midia(m)