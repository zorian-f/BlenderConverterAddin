# Blender Converter — Fusion 360 Add-in

> Seamlessly export Fusion 360 designs to Blender and import them back — with textures, in one click.

![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS-blue)
![Fusion 360](https://img.shields.io/badge/Autodesk-Fusion%20360-orange)
![Blender](https://img.shields.io/badge/Blender-5.0%2B-E87D0D)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB)

---

## What it does

Fusion 360 is great for CAD. Blender is great for rendering. This add-in bridges the gap by automating the conversion between the two — no manual OBJ export, no scale fiddling, no broken textures.

| Direction | What happens |
|---|---|
| **Fusion → Blender** | Exports the active design as GLB, correctly scaled and ready to render |
| **Blender → Fusion** | Imports a GLB/GLTF file back into Fusion as a mesh body, with textures extracted and face groups generated automatically |

---

## Features

- One-click export to GLB from any open Fusion design
- One-click import of any GLB/GLTF file into Fusion
- Automatic scale compensation (Fusion mm ↔ Blender units)
- Texture extraction and preservation during GLB → Fusion import
- Automatic mesh face group generation after import
- Works headlessly — Blender runs in the background, no window pops up
- Cross-platform: Windows and macOS

---

## Requirements

- [Autodesk Fusion 360](https://www.autodesk.com/products/fusion-360/)
- [Blender 5.0+](https://www.blender.org/download/)

---

## Installation

1. Download or clone this repository into your Fusion 360 add-ins folder:

   **Windows**
   ```
   C:\Users\<YourName>\AppData\Roaming\Autodesk\Autodesk Fusion 360\API\AddIns\
   ```

   **macOS**
   ```
   ~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/
   ```

2. In Fusion 360, open **Tools → Add-Ins → Scripts and Add-Ins**, find **BlenderConverterAddin** in the list, and click **Run**.

3. A **Blender Tools** panel will appear in the Fusion 360 toolbar.

---

## First-time setup

On first use, the add-in will ask you to locate your Blender installation:

**Windows** — select `blender.exe`:
```
C:\Program Files\Blender Foundation\Blender 5.0\blender.exe
```

**macOS** — navigate into `Blender.app` and select the binary:
```
/Applications/Blender.app/Contents/MacOS/Blender
```

The path is saved locally and never asked again.

---

## Usage

### Export to GLB (Fusion → Blender)

1. Open a design in Fusion 360
2. Click **Als GLB Exportieren** in the Blender Tools panel
3. Choose a save location for the `.glb` file
4. Open the file in Blender — it's scaled and ready to render

### Import from Blender (GLB → Fusion)

1. Have a design open in Fusion 360
2. Click **GLB Importieren** in the Blender Tools panel
3. Select your `.glb` or `.gltf` file
4. The mesh is imported automatically with textures and face groups

Textures are saved next to the source file in a `<filename>_Fusion_Mesh/` folder.

---

## How it works

```
Fusion 360 (Python)          Blender (headless subprocess)
─────────────────────        ──────────────────────────────
Export button clicked   →    blender -b -P blender_worker.py
  Export OBJ to temp         OBJ_TO_GLB: import → scale ×0.01 → export GLB
  Run Blender                GLB_TO_OBJ: import → join meshes → merge verts
  Show result dialog    ←         → export textures as JPEG → export OBJ ×1000
```

The two scripts run in completely separate Python environments:
- `BlenderConverterAddin.py` runs inside Fusion 360 (uses `adsk` API, no `bpy`)
- `blender_worker.py` runs inside Blender (uses `bpy`/`bmesh`, no `adsk`)

They communicate only through command-line arguments and the filesystem.

---

## Debugging

Set `DEBUG = True` in `config.py`. Log output appears in Fusion 360's **Text Commands** window (`View → Text Commands`).

To test `blender_worker.py` independently:

```bash
# OBJ → GLB
blender -b -P blender_worker.py -- OBJ_TO_GLB input.obj output.glb

# GLB → OBJ
blender -b -P blender_worker.py -- GLB_TO_OBJ input.glb output.obj
```

---

## License

MIT
