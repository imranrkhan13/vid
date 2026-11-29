render-engine: code-rendered film toolchain (frames via headless Chrome, offline Kokoro voice, procedural sound, loudness mux).
Vendored MIT code from Lemo-Opuscar, see licenses/NOTICE-lemo-opuscar.txt. Setup: sh setup.sh. Check: sh smoke.sh.
Status: toolchain only. It is not yet called by the vid API. Memory measured on a 2 GB box: ~790-1080 MB peak while rendering,
~520 MB for Kokoro, so it does not fit Render's free 512 MB plan. mux.sh needs ffmpeg >= 7.
