# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Fusion 360 Add-in that bridges Autodesk Fusion 360 and Blender by automating format conversion. It adds a "Blender Tools" panel to the Fusion 360 toolbar with two commands: export a Fusion design to GLB (for Blender), and import a GLB file back into Fusion 360.

## Architecture

The add-in works by spawning Blender as a headless subprocess to perform the actual model conversion. There are two distinct Python environments involved:

1. **Fusion 360 Python** (`BlenderConverterAddin.py`) — runs inside Fusion 360, uses `adsk.core`/`adsk.fusion` APIs. Cannot use `bpy`.
2. **Blender Python** (`blender_worker.py`) — runs inside the Blender process (`blender -b -P blender_worker.py`), uses `bpy`/`bmesh`. Cannot use Fusion APIs.

Communication between the two is via command-line arguments and the filesystem (temporary directories).

### Conversion Pipelines

- **Export (Fusion → GLB):** Fusion exports as OBJ → Blender imports OBJ, scales ×0.01, exports as GLB
- **Import (GLB → Fusion):** Blender imports GLB, joins meshes, merges vertices, exports textures as JPEG + OBJ with ×1000 scale → Fusion imports OBJ, then auto-generates mesh face groups

The ×0.01 / ×1000 scale factors compensate for Fusion's mm units vs. Blender's generic units.

### Key Files

- [BlenderConverterAddin.py](BlenderConverterAddin.py) — Main entry point. Registers the two toolbar commands, manages the Blender subprocess call, and handles Fusion 360 import/export API calls.
- [blender_worker.py](blender_worker.py) — Blender-side script. Invoked headlessly; reads conversion mode and paths from `sys.argv`. Contains all `bpy`/`bmesh` logic.
- [config.py](config.py) — Global flags (`DEBUG = True/False`) and constants.
- [lib/fusionAddInUtils/](lib/fusionAddInUtils/) — Utility helpers: `log()`/`handle_error()` in `general_utils.py`, `add_handler()` in `event_utils.py`.
- [blender_pfad.txt](blender_pfad.txt) — User-local file storing the path to `blender.exe`. Created on first run via file dialog.

### Event Handler Pattern

Fusion 360 requires subclassing event handler types. Each command has a `CreatedHandler` (sets up the dialog) and an `ExecuteHandler` (runs the conversion). Handler instances must be kept in a Python list to prevent garbage collection — see the `handlers` list in `BlenderConverterAddin.py`.

## Running the Add-in

Load in Fusion 360 via **Tools → Add-Ins → Scripts and Add-Ins**, then select this folder. The add-in is not set to run on startup by default (`runOnStartup: false` in the manifest).

## Testing Blender Worker Independently

```bash
# Test OBJ → GLB conversion
blender.exe -b -P blender_worker.py -- OBJ_TO_GLB input.obj output.glb

# Test GLB → OBJ conversion
blender.exe -b -P blender_worker.py -- GLB_TO_OBJ input.glb output.obj
```

The Blender path is stored in `blender_pfad.txt` (one line, full path to `blender.exe`).

## Debugging

Set `DEBUG = True` in [config.py](config.py). Log output from the Fusion side appears in Fusion 360's **Text Commands** window. The `.vscode/launch.json` is configured for remote debugging on port 9000.

The `commands/` directory contains unused sample templates (commandDialog, paletteShow, paletteSend) that came with the Fusion 360 add-in scaffold — they are not part of the converter logic.
