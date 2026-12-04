# Third-party notices

## eSpeak NG (text-to-speech, "Add free voice")
- Component: the shared library `libespeak-ng` and its `espeak-ng-data` files, installed unmodified from the PyPI wheel `espeakng-loader` (version >=0.2.4, MIT-licensed loader, https://github.com/thewh1teagle/espeakng-loader).
- License of eSpeak NG: GNU General Public License v3.0 (https://github.com/espeak-ng/espeak-ng/blob/master/COPYING).
- Corresponding source: https://github.com/espeak-ng/espeak-ng. We ship no modified copy and no patches.
- How it is used: VGOH loads the library at runtime through `ctypes` (`backend/app/media/tts.py`, and indirectly through the render engine's Kokoro voice, `backend/app/media/kokoro.py`) and exchanges text and PCM audio with it. It is not linked at build time.
- Whoever redistributes a build that bundles this library must keep this notice and provide or point to the source above. The GPL-3.0 text applies to eSpeak NG itself. Whether loading it via ctypes makes the rest of VGOH a combined work under the GPL is a legal question this project has not had reviewed. If that matters for your use, remove `espeakng-loader` from `backend/requirements.txt`; the app then reports "local text-to-speech is not available" and everything else keeps working.
- The eSpeak NG voice is robotic by design. It is the free baseline and the fallback. The default voice is the Kokoro neural model (see the render engine section), which also depends on eSpeak NG for phonemization.

## Render engine (render-engine/)
- Component: code from Lemo-Opuscar by Lemomo (LemoLab), https://github.com/Lemomo-AI/lemo-opuscar, commit 439b98af08b04400f8fd8a8dd19cd773c0c96532. Copyright (c) 2026 SecondFirst Pty Ltd, trading as LemoLab. License: MIT for the code (full text in `render-engine/licenses/MIT.txt`; upstream terms at https://github.com/Lemomo-AI/lemo-opuscar/blob/main/LICENSE). Changes: removed `core/tts/tts_zh.py` and the edge-tts requirement. Upstream's Markdown guides and prompts are CC BY-NC 4.0 and are deliberately not included.
- Fonts (downloaded at setup into `render-engine/core/fonts`): SIL Open Font License 1.1 (ZCOOL KuaiLe, Fredoka, Lilita One, IM FELL English). Copyright lines in `render-engine/licenses/NOTICE-lemo-opuscar.txt`.
- Downloaded at setup, not committed: Kokoro-82M voice model, Apache 2.0 (https://huggingface.co/hexgrad/Kokoro-82M), ONNX files from https://github.com/thewh1teagle/kokoro-onnx (MIT runtime). Pip packages kokoro-onnx, faster-whisper (MIT), playwright-core (Apache 2.0), three (MIT). Whisper speech-check model files are fetched from Hugging Face at first use.
- GPL note: kokoro-onnx depends on `phonemizer` and `espeakng-loader` (eSpeak NG), both GPL-3.0. They are installed from PyPI, not copied into this repository. See the eSpeak NG section above; the same unreviewed-legal-question caveat applies to hosting Kokoro as a service.
