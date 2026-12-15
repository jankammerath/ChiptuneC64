# Chiptune C64

A simple C64 app in pure BASIC v2 with 3-voice SID chiptune music and a rotating 3D wireframe cube animation.

## Running on macOS

Install [VICE](https://vice-emu.sourceforge.io/) (for example via Homebrew):

```bash
brew install vice
```

Then build and launch the demo:

```bash
./launch.sh
```

`launch.sh` automatically compiles `demo.bas` into `demo.prg` (using `petcat` if available, or `tools/bas2prg.py` otherwise) and autostarts it in `x64sc` (or VirtualC64 / Denise if installed). You can also specify a custom emulator binary via `C64_EMU=/path/to/x64sc ./launch.sh`.

## Controls

- `SPACE`: Toggle between wireframe cube and vertices-only mode
- `Q`: Silence SID and exit
