"""Prepare the licensed footage used by the TurboCut editorial guide."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio import config, editorial  # noqa: E402


def verified(path, source):
    if path.stat().st_size != source["size"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == source["sha256"]


def obtain(source, original_dir, copy_from):
    target = original_dir / source["file"]
    if target.is_file() and verified(target, source):
        return target
    print(f"Preparando {source['title']}…", flush=True)
    with tempfile.TemporaryDirectory(prefix="referencia-", dir=original_dir) as work:
        partial = Path(work) / source["file"]
        if copy_from:
            shutil.copyfile(copy_from / source["file"], partial)
        else:
            req = urllib.request.Request(source["download"], headers={"User-Agent": "TurboCutEditorial/1.0"})
            with urllib.request.urlopen(req, timeout=30) as response, partial.open("wb") as stream:
                # The manifest records the precise size of the reviewed public file.
                remaining = source["size"] + 1
                while remaining:
                    chunk = response.read(min(remaining, 1024 * 1024))
                    if not chunk:
                        break
                    stream.write(chunk)
                    remaining -= len(chunk)
        if not verified(partial, source):
            raise ValueError(f"O arquivo de {source['title']} não corresponde ao tamanho e ao SHA-256 do catálogo.")
        partial.replace(target)
    return target


def export(scene, source, directory, ffmpeg):
    output = directory / (scene["id"] + ".mp4")
    with tempfile.TemporaryDirectory(prefix="cena-", dir=directory) as work:
        partial = Path(work) / output.name
        cmd = [ffmpeg, "-nostdin", "-v", "error", "-ss", str(scene["start"]), "-i", str(source),
               "-t", f"{scene['end'] - scene['start']:.3f}", "-map", "0:v:0", "-map", "0:a:0?",
               "-vf", "scale=960:-2", "-c:v", "libx264", "-crf", "24", "-preset", "fast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
               str(partial)]
        subprocess.run(cmd, check=True, timeout=180)
        partial.replace(output)


def credits(catalog, directory):
    lines = ["# Créditos das cenas de referência", "",
             "Modificações feitas pelo TurboCut. Recorte de tempo, redução da resolução e conversão para MP4.", ""]
    for scene in catalog["scenes"]:
        source = catalog["sources"][scene["source"]]
        lines += [f"- {scene['id']}.mp4 · {scene['pt-BR']['title']} · {source['author']} · "
                  f"[{source['title']}]({source['page']}) · [{source['license']}]({source['license_url']}) · "
                  f"{scene['start']:g}–{scene['end']:g} s"]
    (directory / "CREDITOS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Baixa, verifica e prepara as cenas licenciadas de referência do TurboCut.")
    parser.add_argument("--data-dir", type=Path, default=config.DATA_DIR, help="Pasta de dados desta instalação.")
    parser.add_argument("--originais", type=Path, help="Reaproveita os arquivos originais desta pasta.")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.exit(1, "O FFmpeg é necessário para preparar as cenas.\n")
    base = args.data_dir / "editorial"
    original_dir, clips = base / "originais", base / "cenas"
    original_dir.mkdir(parents=True, exist_ok=True)
    clips.mkdir(parents=True, exist_ok=True)
    catalog = editorial.catalog()
    try:
        sources = {key: obtain(data, original_dir, args.originais) for key, data in catalog["sources"].items()}
        for scene in catalog["scenes"]:
            export(scene, sources[scene["source"]], clips, ffmpeg)
            print(f"Pronto: {scene['pt-BR']['title']}", flush=True)
        credits(catalog, clips)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Não foi possível preparar as cenas: {error}\n")
    print(f"{len(catalog['scenes'])} cenas e seus créditos em {clips}")


if __name__ == "__main__":
    main()
