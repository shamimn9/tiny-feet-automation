# Voice cloning prototype (experimental)

This prototype is kept separate from the existing Piper pipeline. Piper remains
the stable fallback. The adapter tests reference-based Urdu voice cloning with
`mlwithabdullah/omnivoice-urdu-3h`.

## Important limitations

- The model card reports Urdu-first voice cloning and English support, but this
  is an experimental third-party checkpoint; actual similarity and pronunciation
  must be auditioned with your own recording.
- The model files are gated on Hugging Face: sign in, review/accept the model
  conditions, and authenticate before the first download.
- The model card lists Apache-2.0 for the checkpoint. Review the base model,
  package, and dependency licenses separately before monetized publication.
- Your RTX 3050 Ti has 4 GB VRAM. This prototype defaults to CPU to avoid CUDA
  out-of-memory errors. CPU inference may be slow. Do not assume GPU mode fits.
- The prototype accepts Urdu-script text. Roman Urdu is not automatically
  transliterated here. Keep Roman Urdu captions separate from Urdu-script
  narration until a transliteration and English-term strategy is validated.
- `instruct` style control is not used in the cloning call because the model
  card documents voice cloning and voice design as separate examples. The
  initial goal is to preserve your reference voice; deeper delivery will be
  evaluated after the first sample rather than promised.

## Install in a separate Conda environment

Do not install this experimental stack into the working `viralurdu` environment
yet. It may change PyTorch or other dependencies used by ComfyUI/Piper.

```powershell
conda create -n viralurdu-clone python=3.11 -y
conda activate viralurdu-clone
python -m pip install --upgrade pip
python -m pip install -r requirements-voice-clone.txt
```

Sign in to Hugging Face and accept the model conditions on:
https://huggingface.co/mlwithabdullah/omnivoice-urdu-3h

Then authenticate in the environment (if required):

```powershell
python -m pip install -U huggingface_hub
hf auth login
```

## Generate a first audition

Run from the project root. Use Urdu script for the spoken text:

```powershell
python -m voice_clone.omnivoice_adapter --text "السلام علیکم، آج ہم مصنوعی ذہانت کے بارے میں بات کریں گے۔" --reference "data/shamir_voice_reference.wav" --output "output/shamir-clone-test.wav" --device cpu
```

Listen to `output/shamir-clone-test.wav`. Compare it with the original reference.
Check voice identity, Pakistani pronunciation, clarity, pauses, and whether the
voice sounds too deep or artificial. Adjust `--speed` (e.g. 0.92–1.02) only after
the first sample works.

If CPU inference completes and you want to test GPU mode, first run:

```powershell
nvidia-smi
```

Then try `--device cuda:0` only as an experiment. If it runs out of memory,
return to CPU. GPU mode is not guaranteed on 4 GB VRAM.

## Production integration is intentionally postponed

Do not switch the full video pipeline from Piper yet. First approve a generated
sample. Once Urdu-script narration, English technical words, speed, and voice
similarity are satisfactory, the adapter can be integrated behind a
`VOICE_ENGINE` setting with Piper as fallback.
