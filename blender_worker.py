import bpy
import bmesh
import sys
import os

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def is_exportable_image(img: bpy.types.Image) -> bool:
    if img is None: return False
    if img.type in {'RENDER_RESULT', 'COMPOSITING'}: return False
    return True

def iter_image_texture_nodes_from_object(obj: bpy.types.Object):
    if not obj or obj.type != "MESH": return
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree: continue
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and getattr(node, "image", None):
                yield node, node.image

def export_image_as_jpeg(img: bpy.types.Image, out_dir: str) -> str | None:
    if not is_exportable_image(img): return None
    os.makedirs(out_dir, exist_ok=True)
    safe_name = "".join("_" if c in '<>:"/\\|?*\n\r\t' else c for c in img.name).strip()
    if not safe_name: safe_name = "texture"
    out_path = os.path.join(out_dir, safe_name + ".jpg")
    
    try:
        img.update()
        if not img.has_data and img.source == 'FILE' and img.filepath: 
            img.reload()
        _ = img.size[0]
    except: pass

    scene = bpy.context.scene
    prev_fmt = scene.render.image_settings.file_format
    prev_quality = scene.render.image_settings.quality
    try:
        scene.render.image_settings.file_format = 'JPEG'
        scene.render.image_settings.quality = 95
        img.save_render(out_path)
        if os.path.exists(out_path): return out_path
        return None
    except Exception as e:
        return None
    finally:
        scene.render.image_settings.file_format = prev_fmt
        scene.render.image_settings.quality = prev_quality

def join_meshes(objs):
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes: return None
    if len(meshes) == 1: return meshes[0]
    if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    return bpy.context.view_layer.objects.active

def merge_by_distance_bmesh(obj, distance: float):
    if not obj or obj.type != "MESH": return
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    me = obj.data
    bm = bmesh.from_edit_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=distance)
    bmesh.update_edit_mesh(me, loop_triangles=False, destructive=True)
    bpy.ops.object.mode_set(mode='OBJECT')

def export_and_relink_textures(obj, dest_dir: str):
    used_nodes = list(iter_image_texture_nodes_from_object(obj))
    unique_imgs = {img for _, img in used_nodes if is_exportable_image(img)}
    
    img_to_newpath = {}
    for img in unique_imgs:
        new_path = export_image_as_jpeg(img, dest_dir)
        if new_path: img_to_newpath[img] = new_path

    # --- DAS IST DER NEUE MAGISCHE TEIL ---
    # Wir zerstören das komplexe GLB-Material und bauen ein simples Material für den OBJ-Exporter
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree: continue
        
        # Suchen, ob dieses Material ein exportiertes Bild nutzt
        mat_img = None
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and getattr(node, "image", None) in img_to_newpath:
                mat_img = node.image
                break
                
        if not mat_img: continue
        
        new_path = img_to_newpath[mat_img]
        try:
            new_img = bpy.data.images.load(new_path, check_existing=True)
        except: continue
        
        # 1. Alle alten Nodes löschen
        mat.node_tree.nodes.clear()
        
        # 2. Simples Setup für den Exporter aufbauen
        out_node = mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
        bsdf_node = mat.node_tree.nodes.new('ShaderNodeBsdfPrincipled')
        tex_node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex_node.image = new_img
        
        # 3. Nodes hart miteinander verbinden
        mat.node_tree.links.new(tex_node.outputs['Color'], bsdf_node.inputs['Base Color'])
        mat.node_tree.links.new(bsdf_node.outputs['BSDF'], out_node.inputs['Surface'])

def export_obj_scaled(obj, out_path: str, export_scale: float):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    orig_scale = obj.scale.copy()
    try:
        obj.scale = (orig_scale.x * export_scale, orig_scale.y * export_scale, orig_scale.z * export_scale)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

        if hasattr(bpy.ops.wm, "obj_export"):
            kwargs = {"filepath": out_path, "export_selected_objects": True}
            op = bpy.ops.wm.obj_export
            props = getattr(op, "get_rna_type")().properties.keys()
            
            for p in ("apply_transform", "apply_transforms", "export_apply_transform"):
                if p in props: kwargs[p] = False
            if "forward_axis" in props: kwargs["forward_axis"] = "NEGATIVE_Y"
            if "up_axis" in props: kwargs["up_axis"] = "Z"
            
            if "export_materials" in props: kwargs["export_materials"] = True
            if "export_uv" in props: kwargs["export_uv"] = True
            if "export_normals" in props: kwargs["export_normals"] = True
            if "path_mode" in props: kwargs["path_mode"] = 'STRIP' 
            
            op(**kwargs)
        else:
            bpy.ops.export_scene.obj(
                filepath=out_path, use_selection=True, use_materials=True, 
                use_uvs=True, path_mode='STRIP', axis_forward='-Y', axis_up='Z'
            )
    finally:
        obj.scale = (1.0 / export_scale, 1.0 / export_scale, 1.0 / export_scale)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.scale = orig_scale

# --- MAIN LOGIC ---
if __name__ == "__main__":
    try:
        argv = sys.argv
        if "--" not in argv: sys.exit(1)
        args = argv[argv.index("--") + 1:]
        
        mode = args[0]
        clear_scene()

        if mode == "OBJ_TO_GLB":
            input_path = args[1]
            output_path = args[2]
            
            if not os.path.exists(input_path): sys.exit(1)
                
            bpy.ops.wm.obj_import(filepath=input_path, up_axis='Z', forward_axis='NEGATIVE_X')
            
            if not bpy.context.selected_objects: sys.exit(1)
                
            for obj in bpy.context.selected_objects:
                obj.scale = (0.01, 0.01, 0.01)
                
            bpy.ops.export_scene.gltf(filepath=output_path, export_yup=False, export_format='GLB')
            
            if not os.path.exists(output_path): sys.exit(1)

        elif mode == "GLB_TO_OBJ":
            input_path = args[1]
            output_obj_path = args[2] 
            output_dir = os.path.dirname(output_obj_path)
            
            if not os.path.exists(input_path): sys.exit(1)
            
            bpy.ops.import_scene.gltf(filepath=input_path)
            imported = list(bpy.context.selected_objects)
            
            if not imported: sys.exit(1)

            joined = join_meshes(imported)
            if joined:
                merge_by_distance_bmesh(joined, 0.0001)
                export_and_relink_textures(joined, output_dir)
                export_obj_scaled(joined, output_obj_path, 1000)
                
            if not os.path.exists(output_obj_path): sys.exit(1)

    except Exception as e:
        sys.exit(1)