"""Experimental Urdu voice-cloning adapter using OmniVoice-Urdu-3h.

This is deliberately separate from Piper. It is an audition prototype, not yet
wired into the production video pipeline.
"""
from __future__ import annotations

import argparse
from pathlib import Path


DEFAULT_MODEL = "mlwithabdullah/omnivoice-urdu-3h"


def generate(text: str, reference: Path, output: Path, device: str = "cpu",
             speed: float = 1.0, steps: int = 16) -> Path:
    if not text.strip():
        raise ValueError("Text is empty. Provide Urdu-script text for this prototype.")
    if not reference.is_file():
        raise FileNotFoundError(f"Reference audio not found: {reference}")

    try:
        import soundfile as sf
        import torch
        from omnivoice import OmniVoice
    except ImportError as exc:
        raise RuntimeError(
            "Voice-cloning dependencies are missing. See requirements-voice-clone.txt "
            "and docs/VOICE_CLONING_PROTOTYPE.md."
        ) from exc

    # 4 GB laptop GPU: CPU is the safe first test. GPU can be attempted later
    # only after checking the model's actual memory footprint.
    dtype = torch.float32 if device == "cpu" else torch.float16
    model = OmniVoice.from_pretrained(
        DEFAULT_MODEL,
        device_map=device,
        dtype=dtype,
        load_asr=True,
    )
    audio = model.generate(
        text=text,
        ref_audio=str(reference),
        speed=speed,
        num_step=steps,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    waveform = audio[0]
    if hasattr(waveform, "detach"):
        waveform = waveform.detach().cpu().numpy()
    sf.write(str(output), waveform, 24000)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Experimental Urdu voice-cloning audition")
    parser.add_argument("--text", required=True, help="Urdu-script text to speak")
    parser.add_argument("--reference", default="data/shamir_voice_reference.wav")
    parser.add_argument("--output", default="output/shamir-clone-test.wav")
    parser.add_argument("--device", choices=["cpu", "cuda:0"], default="cpu")
    parser.add_argument("--speed", type=float, default=0.96)
    parser.add_argument("--steps", type=int, default=16)
    args = parser.parse_args()
    result = generate(args.text, Path(args.reference), Path(args.output),
                      args.device, args.speed, args.steps)
    print(f"Generated audition: {result.resolve()}")


if __name__ == "__main__":
    main()
