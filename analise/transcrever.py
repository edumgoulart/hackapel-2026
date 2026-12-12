"""Transcreve um vídeo/áudio em português para Markdown com faster-whisper.

Uso: .venv/bin/python analise/transcrever.py "caminho/do/video.mp4" [saida.md]
"""
import os
import sys
import site
from pathlib import Path

# expõe as bibliotecas CUDA instaladas via pip (cuBLAS/cuDNN) ao ctranslate2
for sp in site.getsitepackages():
    for lib in ("nvidia/cublas/lib", "nvidia/cudnn/lib"):
        p = Path(sp) / lib
        if p.exists():
            os.environ["LD_LIBRARY_PATH"] = f"{p}:{os.environ.get('LD_LIBRARY_PATH', '')}"

import subprocess  # noqa: E402

import numpy as np  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402


def carrega_audio(caminho: Path) -> np.ndarray:
    """Extrai o áudio com ffmpeg (16 kHz, mono) sem depender do PyAV."""
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(caminho),
           "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    bruto = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(bruto, dtype=np.float32)


def hhmmss(s: float) -> str:
    s = int(s)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def main():
    entrada = Path(sys.argv[1])
    saida = Path(sys.argv[2]) if len(sys.argv) > 2 else entrada.with_suffix(".md")
    try:
        model = WhisperModel("large-v3-turbo", device="cuda", compute_type="int8_float16")
    except Exception as e:  # sem GPU utilizável: cai para CPU
        print("GPU indisponível, usando CPU:", e)
        model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8")
    segs, info = model.transcribe(carrega_audio(entrada), language="pt", vad_filter=True, beam_size=5,
                                  initial_prompt="Apresentação do HackaPel 2026, Defesa Civil de Pelotas, "
                                                 "Canal São Gonçalo, Lagoa dos Patos, Laranjal, Colônia Z3, dique.")
    linhas = [f"# Transcrição: {entrada.name}", "", f"Duração: {hhmmss(info.duration)} · transcrito com Whisper large-v3-turbo", ""]
    bloco, inicio = [], None
    for s in segs:
        print(f"[{hhmmss(s.start)}] {s.text.strip()}", flush=True)
        if inicio is None:
            inicio = s.start
        bloco.append(s.text.strip())
        if s.end - inicio > 60:  # parágrafo a cada ~1 min
            linhas += [f"**[{hhmmss(inicio)}]** " + " ".join(bloco), ""]
            bloco, inicio = [], None
    if bloco:
        linhas += [f"**[{hhmmss(inicio)}]** " + " ".join(bloco), ""]
    saida.write_text("\n".join(linhas), encoding="utf-8")
    print("ok:", saida)


if __name__ == "__main__":
    main()
