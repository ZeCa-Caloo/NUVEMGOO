import os
import zipfile
import requests
from io import BytesIO

# Caminho do diretório onde o FFmpeg será instalado
target_dir = os.path.join("bin", "ffmpeg")
os.makedirs(target_dir, exist_ok=True)

# URL oficial (build completa de Gyan.dev)
url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"

print("🔄 Baixando FFmpeg (pode levar alguns minutos)...")
resp = requests.get(url, timeout=120)
resp.raise_for_status()

with zipfile.ZipFile(BytesIO(resp.content)) as z:
    members = [m for m in z.namelist() if "/bin/" in m and (m.endswith("ffmpeg.exe") or m.endswith("ffprobe.exe"))]
    for m in members:
        filename = os.path.basename(m)
        dest = os.path.join(target_dir, filename)
        with z.open(m) as src, open(dest, "wb") as dst:
            dst.write(src.read())
        print(f"✅ {filename} salvo em {dest}")

print("\n🎉 FFmpeg pronto!")
print(f"Arquivos criados em: {os.path.abspath(target_dir)}")
