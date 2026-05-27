import adsk.core, adsk.fusion, traceback
import os, subprocess, sys, tempfile, shutil

app = adsk.core.Application.get()
ui = app.userInterface
handlers = []

CONFIG_FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "blender_pfad.txt")

def _resolve_blender(path):
    """Normalize whatever the user picked into the actual Blender binary path.
    On macOS, accepts either Blender.app or the inner Contents/MacOS/Blender."""
    if not path:
        return None
    path = path.strip().rstrip('/')
    if sys.platform == 'darwin' and path.lower().endswith('.app'):
        path = os.path.join(path, 'Contents', 'MacOS', 'Blender')
    return path

def _is_valid_blender(path):
    if not path or not os.path.exists(path):
        return False
    if sys.platform == 'darwin':
        return os.path.basename(path).lower() == 'blender'
    return path.lower().endswith('blender.exe')

def _save_blender_path(path):
    with open(CONFIG_FILE, 'w') as f:
        f.write(path)

def get_blender_path():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            saved_path = f.read().strip()
        if _is_valid_blender(saved_path):
            return saved_path

    # Step 1: auto-detect on macOS
    if sys.platform == 'darwin':
        default_path = '/Applications/Blender.app/Contents/MacOS/Blender'
        if _is_valid_blender(default_path):
            _save_blender_path(default_path)
            return default_path

        # Step 2: folder dialog to pick Blender.app (a .app is a directory on macOS)
        ui.messageBox(
            "Willkommen beim Blender Konverter!\n\n"
            "Blender wurde nicht im Standardpfad gefunden.\n"
            "Bitte wähle im nächsten Fenster den Ordner 'Blender.app' aus "
            "(normalerweise in /Applications)."
        )
        folderDlg = ui.createFolderDialog()
        folderDlg.title = "Bitte wähle 'Blender.app' aus"
        if folderDlg.showDialog() == adsk.core.DialogResults.DialogOK:
            resolved = _resolve_blender(folderDlg.folder)
            if _is_valid_blender(resolved):
                _save_blender_path(resolved)
                ui.messageBox("Perfekt! Der Pfad wurde gespeichert. Das Tool startet jetzt.")
                return resolved

        # Step 3: manual path entry fallback
        result, cancelled = ui.inputBox(
            "Pfad konnte nicht automatisch ermittelt werden.\n\n"
            "Bitte gib den vollständigen Pfad zur Blender-Programmdatei ein\n"
            "(z. B. /Applications/Blender.app/Contents/MacOS/Blender):",
            "Blender-Pfad eingeben",
            "/Applications/Blender.app/Contents/MacOS/Blender"
        )
        if cancelled:
            return None
        resolved = _resolve_blender(result)
        if _is_valid_blender(resolved):
            _save_blender_path(resolved)
            ui.messageBox("Perfekt! Der Pfad wurde gespeichert. Das Tool startet jetzt.")
            return resolved
        ui.messageBox("Fehler: Der eingegebene Pfad ist keine gültige Blender-Programmdatei. Vorgang abgebrochen.")
        return None

    # Windows: file picker for blender.exe
    ui.messageBox(
        "Willkommen beim Blender Konverter!\n\n"
        "Bitte suche im nächsten Fenster nach der 'blender.exe'."
    )
    fileDlg = ui.createFileDialog()
    fileDlg.title = "Bitte wähle deine blender.exe aus"
    fileDlg.filter = "Blender Executable (blender.exe)"
    if fileDlg.showOpen() == adsk.core.DialogResults.DialogOK:
        selected_path = fileDlg.filename
        if _is_valid_blender(selected_path):
            _save_blender_path(selected_path)
            ui.messageBox("Perfekt! Der Pfad wurde gespeichert. Das Tool startet jetzt.")
            return selected_path
        ui.messageBox("Fehler: Du musst zwingend die Datei 'blender.exe' auswählen. Vorgang abgebrochen.")
        return None
    return None

def get_startupinfo():
    if os.name == 'nt':
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return info
    return None

# ==========================================
# BUTTON 1: FUSION -> OBJ -> GLB (Export)
# ==========================================
class ExportObjToGlbExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self):
        super().__init__()
    def notify(self, args):
        temp_dir = None
        try:
            blender_exe = get_blender_path()
            if not blender_exe: return

            design = app.activeProduct
            if not design:
                ui.messageBox('Bitte öffne ein 3D-Modell, bevor du exportierst.')
                return
            
            fileDlg = ui.createFileDialog()
            fileDlg.title = "Speicherort für das finale GLB wählen"
            fileDlg.filter = "GLB Files (*.glb)"
            fileDlg.initialFilename = "Export_Modell.glb"
            if fileDlg.showSave() != adsk.core.DialogResults.DialogOK:
                return
                
            output_glb = fileDlg.filename
            if not output_glb.lower().endswith('.glb'):
                output_glb += '.glb'
            
            temp_dir = tempfile.mkdtemp()
            temp_obj = os.path.join(temp_dir, "fusion_export.obj")
            
            progress = ui.createProgressDialog()
            progress.cancelButtonText = "Abbrechen"
            progress.isBackgroundDependent = False
            progress.show("Konvertiere zu GLB", "Exportiere OBJ aus Fusion...", 0, 100)
            
            exportMgr = design.exportManager
            objOptions = exportMgr.createOBJExportOptions(design.rootComponent, temp_obj)
            success = exportMgr.execute(objOptions)
            
            if not success or not os.path.exists(temp_obj):
                progress.hide()
                ui.messageBox("FEHLER: Fusion konnte das Modell nicht exportieren.")
                return
            
            progress.message = "Blender konvertiert im Hintergrund (bitte warten)..."
            adsk.doEvents()
            
            worker_script = os.path.join(os.path.dirname(os.path.realpath(__file__)), "blender_worker.py")
            subprocess.run(
                [blender_exe, "-b", "-P", worker_script, "--", "OBJ_TO_GLB", temp_obj, output_glb], 
                check=True, startupinfo=get_startupinfo()
            )
            
            progress.hide()
            if os.path.exists(output_glb):
                ui.messageBox(f'Erfolgreich als GLB exportiert!\n\nDatei liegt hier:\n{output_glb}')
            else:
                ui.messageBox(f'FEHLER: Blender hat keine Datei erstellt!')
            
        except subprocess.CalledProcessError as e:
            if 'progress' in locals(): progress.hide()
            ui.messageBox(f'FEHLER: Blender-Skript ist abgestürzt (Exit Code {e.returncode}).')
        except:
            if 'progress' in locals(): progress.hide()
            ui.messageBox('Fehler:\n{}'.format(traceback.format_exc()))
        finally:
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir, ignore_errors=True)

class ExportObjToGlbCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def __init__(self):
        super().__init__()
    def notify(self, args):
        onExecute = ExportObjToGlbExecuteHandler()
        args.command.execute.add(onExecute)
        handlers.append(onExecute)

# ==========================================
# BUTTON 2: GLB -> OBJ -> FUSION IMPORT
# ==========================================
class ImportGlbToObjExecuteHandler(adsk.core.CommandEventHandler):
    def __init__(self):
        super().__init__()
    def notify(self, args):
        try:
            blender_exe = get_blender_path()
            if not blender_exe: return

            design = app.activeProduct
            if not design:
                ui.messageBox('Bitte öffne ein Design, um das Mesh einzufügen.')
                return

            fileDlg = ui.createFileDialog()
            fileDlg.title = "Wähle eine GLB/GLTF Datei zum Importieren"
            fileDlg.filter = "GLB/GLTF Files (*.glb *.gltf)"
            if fileDlg.showOpen() != adsk.core.DialogResults.DialogOK:
                return
            input_glb = fileDlg.filename
            
            # --- Permanenter Ordner, damit die Texturen überleben ---
            base_dir = os.path.dirname(input_glb)
            base_name = os.path.splitext(os.path.basename(input_glb))[0]
            output_dir = os.path.join(base_dir, base_name + "_Fusion_Mesh")
            
            if not os.path.exists(output_dir):
                os.makedirs(output_dir)
                
            out_obj = os.path.join(output_dir, base_name + ".obj")
            
            progress = ui.createProgressDialog()
            progress.cancelButtonText = "Abbrechen"
            progress.isBackgroundDependent = False
            progress.show("Importiere GLB", "Blender konvertiert inkl. Texturen (bitte warten)...", 0, 100)
            adsk.doEvents()
            
            worker_script = os.path.join(os.path.dirname(os.path.realpath(__file__)), "blender_worker.py")
            subprocess.run(
                [blender_exe, "-b", "-P", worker_script, "--", "GLB_TO_OBJ", input_glb, out_obj], 
                check=True, startupinfo=get_startupinfo()
            )
            
            progress.message = "Lade Modell vollautomatisch in Fusion..."
            adsk.doEvents()
            
            if not os.path.exists(out_obj):
                progress.hide()
                ui.messageBox("FEHLER: Konvertierung fehlgeschlagen! Blender hat kein OBJ geschrieben.")
                return
            
            # VOLLAUTOMATISCHER IMPORT IN FUSION
            meshBodies = design.rootComponent.meshBodies
            meshBodies.add(out_obj, adsk.fusion.MeshUnits.MillimeterMeshUnit)
            
            new_mesh = meshBodies.item(meshBodies.count - 1)
            ui.activeSelections.clear()
            ui.activeSelections.add(new_mesh)
            
            progress.hide()
            
            # VOLLAUTOMATISCHER START DER NETZFLÄCHENGRUPPEN
            try:
                cmd = ui.commandDefinitions.itemById('MeshGenerateFaceGroupsCommand')
                if cmd:
                    cmd.execute()
                else:
                    app.executeTextCommand(u'Commands.Start MeshGenerateFaceGroupsCommand')
            except:
                pass 
                
        except subprocess.CalledProcessError as e:
            if 'progress' in locals(): progress.hide()
            ui.messageBox(f'FEHLER: Blender-Skript ist abgestürzt (Exit Code {e.returncode}).')
        except:
            if 'progress' in locals(): progress.hide()
            ui.messageBox('Fehler:\n{}'.format(traceback.format_exc()))

class ImportGlbToObjCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def __init__(self):
        super().__init__()
    def notify(self, args):
        onExecute = ImportGlbToObjExecuteHandler()
        args.command.execute.add(onExecute)
        handlers.append(onExecute)

# ==========================================
# ADD-IN START & STOP ROUTINEN
# ==========================================
def run(context):
    try:
        workspaces = ui.workspaces
        modelingWorkspace = workspaces.itemById('FusionSolidEnvironment')
        toolbarPanels = modelingWorkspace.toolbarPanels
        
        blenderPanel = toolbarPanels.itemById('BlenderToolsPanel_V5')
        if blenderPanel: blenderPanel.deleteMe() 
            
        blenderPanel = toolbarPanels.add('BlenderToolsPanel_V5', 'Blender Tools', '', False)
        
        icon_export = './resources/export'
        icon_import = './resources/import'

        cmdDef1 = ui.commandDefinitions.itemById('ExportObjToGlbCmd_V5')
        if cmdDef1: cmdDef1.deleteMe()
        cmdDef1 = ui.commandDefinitions.addButtonDefinition('ExportObjToGlbCmd_V5', 'Als GLB Exportieren', 'Exportiert in GLB', icon_export)
        onCommandCreated1 = ExportObjToGlbCreatedHandler()
        cmdDef1.commandCreated.add(onCommandCreated1)
        handlers.append(onCommandCreated1)
        
        button1 = blenderPanel.controls.addCommand(cmdDef1)
        button1.isPromoted = True
        button1.isPromotedByDefault = True
        
        cmdDef2 = ui.commandDefinitions.itemById('ImportGlbToObjCmd_V5')
        if cmdDef2: cmdDef2.deleteMe()
        cmdDef2 = ui.commandDefinitions.addButtonDefinition('ImportGlbToObjCmd_V5', 'GLB Importieren', 'Importiert GLB', icon_import)
        onCommandCreated2 = ImportGlbToObjCreatedHandler()
        cmdDef2.commandCreated.add(onCommandCreated2)
        handlers.append(onCommandCreated2)
        
        button2 = blenderPanel.controls.addCommand(cmdDef2)
        button2.isPromoted = True
        button2.isPromotedByDefault = True

    except:
        ui.messageBox('Fehler beim Starten:\n{}'.format(traceback.format_exc()))

def stop(context):
    try:
        workspaces = ui.workspaces
        modelingWorkspace = workspaces.itemById('FusionSolidEnvironment')
        toolbarPanels = modelingWorkspace.toolbarPanels
        
        blenderPanel = toolbarPanels.itemById('BlenderToolsPanel_V5')
        if blenderPanel: blenderPanel.deleteMe()
        
        def1 = ui.commandDefinitions.itemById('ExportObjToGlbCmd_V5')
        if def1: def1.deleteMe()
        def2 = ui.commandDefinitions.itemById('ImportGlbToObjCmd_V5')
        if def2: def2.deleteMe()
    except:
        pass