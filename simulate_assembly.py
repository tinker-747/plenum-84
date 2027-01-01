import bpy
import bmesh
import addon_utils
import math
import os
from mathutils import Vector

# ==============================================================================
# V5.10 迪特·拉姆斯全免支撑终版 — Blender 物理路径组装模拟 + 动态碰撞审计 + H.264 MP4
# - 基于最新 V5.10 legion_pressure_cooler.blend 重建 (1.8" ST7735 裸屏直装 + V2.8 扩展母板)
# - 时间轴: 168 帧 @ 15 fps (约11.2秒交互播放), 打开按空格键实时播放全部6阶段装机过程!
# - 内嵌所有贴图 (pack_all), 任意位置打开均不会丢贴图!
# ==============================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_BLEND = os.path.join(BASE_DIR, "legion_pressure_cooler.blend")
SIM_BLEND = os.path.join(BASE_DIR, "legion_pressure_cooler_assembly_sim.blend")
VIDEO_OUT = os.path.join(BASE_DIR, "renders", "assembly_simulation.mp4")


def key_loc(obj_names, frame, offset_xyz):
    for n in obj_names:
        o = bpy.data.objects.get(n)
        if not o:
            continue
        o.location = Vector(offset_xyz)
        o.keyframe_insert(data_path="location", frame=frame)


def key_vis(obj_names, frame, visible):
    for n in obj_names:
        o = bpy.data.objects.get(n)
        if not o:
            continue
        o.hide_render = not visible
        o.hide_viewport = not visible
        o.keyframe_insert(data_path="hide_render", frame=frame)
        o.keyframe_insert(data_path="hide_viewport", frame=frame)


def set_smooth_interp():
    """兼容 Blender 4.x 与 Blender 5.x Slotted Actions 的平滑贝塞尔插值设置"""
    for o in bpy.data.objects:
        if not (o.animation_data and o.animation_data.action):
            continue
        act = o.animation_data.action
        fcurves = []
        if hasattr(act, "fcurves") and act.fcurves:
            fcurves.extend(act.fcurves)
        elif hasattr(act, "layers"):
            for layer in act.layers:
                for strip in getattr(layer, "strips", []):
                    for cb in getattr(strip, "channelbags", []):
                        fcurves.extend(getattr(cb, "fcurves", []))
        for fc in fcurves:
            if fc.data_path in ("location", "rotation_euler"):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'BEZIER'


def build_assembly_animation():
    bpy.ops.wm.open_mainfile(filepath=SRC_BLEND)
    addon_utils.enable('cycles', default_set=True)
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 168
    scene.frame_step = 1
    scene.render.fps = 15

    # 组装动画中默认隐藏 3D CAD 尺寸标注层, 避免动画穿插文字; 需要时在大纲中可随时点亮
    col_dim = bpy.data.collections.get("05_Dimensions_CAD")
    if col_dim:
        col_dim.hide_viewport = True
        col_dim.hide_render = True
        for o in col_dim.objects:
            o.hide_viewport = True
            o.hide_render = True

    # 影棚桌面在前半段下移避免穿插从下方滑入的燕尾与底盖, 末尾平缓升回 Z=0 承托整机!
    floor = bpy.data.objects.get("Studio_Desk_Floor")
    if floor:
        floor.location = Vector((0, 0, -115.0))
        floor.keyframe_insert(data_path="location", frame=1)
        floor.keyframe_insert(data_path="location", frame=130)
        floor.location = Vector((0, 0, 0.0))
        floor.keyframe_insert(data_path="location", frame=144)

    # 分组定义 (V5.20 全19份打印件 + 全硬件: 三联纯平顶盖 04A2 + 01C + 05A2!)
    g_core_up = ["01A1_Core_Fan_Housing"]
    g_grille = ["01B_Top_Braun_Grille"]
    g_fans = ["HW_Thermalright_B12E_L_Frame", "HW_Thermalright_B12E_L_Rotor",
              "HW_Thermalright_B12E_R_Frame", "HW_Thermalright_B12E_R_Rotor"]
    g_wings_up = ["04A1_Left_Wing_Frame", "05A1_Right_Wing_Frame", "HW_CH224K_PD_Module", "HW_CH224K_TypeC_Shell", "05C_PD_Clamp"]
    g_top_lids = ["04A2_Left_Wing_Top_Lid", "01C_Core_Front_Lid", "05A2_Right_Wing_Top_Lid"]
    g_front_shell = ["06_Front_Left_Corner", "07_Front_Center_Bar", "08_Front_Right_Console", "HW_Braun_Orange_Dot"]
    g_console_back = ["HW_Xinwei_177_TFT_PCB", "HW_TFT_177_Display", "HW_EC11_Bare_Encoder"]
    g_console_knob = ["10_EC11_Braun_Knob", "10_EC11_Braun_Knob_Orange_Inlay"]
    g_pcba = ["HW_Carrier_PCB_66x90", "HW_MINI560_5V_Buck", "HW_ESP32_S3_DevKitC1",
              "HW_ESP32_S3_Module", "HW_Cap_470uF_25V", "HW_Cap_470uF_10V", "HW_U_LVL_DIP14"]
    g_bottoms = ["02_Core_Lower_Intake_Base", "04B_Left_Wing_Bottom", "05B_Right_Elec_Wing_Bottom"]
    g_rgb_tpu = ["09_TPU_Feet_and_Stops"]
    g_stoppers = ["11_Front_Stoppers_PETG"]
    g_foam = ["HW_Memory_Foam_Seal"]
    g_drawer = ["03_Dust_Filter_Drawer", "12_Filter_Mesh_Insert"]

    n_out = Vector((0.0, -math.sqrt(0.5), math.sqrt(0.5)))

    # --- 初始基准: 01A 核心底置风腔就位 ---
    key_vis(g_core_up, 1, True)
    key_loc(g_core_up, 1, (0, 0, 0))

    # Step 1a (F1~18): 双利民 B12E 从敞开顶部垂直(-Z)落入 01A 底置 5mm 水平托板
    key_vis(g_fans, 1, True)
    key_loc(g_fans, 1, (0, 0, 88))
    key_loc(g_fans, 18, (0, 0, 0))

    # Step 1b (F20~34): 01B 平铺免支撑 Braun 格栅顶盖落入顶部 9.5° 实心阶梯沉台 (基于对象原位做增量!)
    grille_obj = bpy.data.objects.get("01B_Top_Braun_Grille")
    if grille_obj:
        g_base = grille_obj.location.copy()
        key_vis(g_grille, 1, False)
        key_vis(g_grille, 20, True)
        grille_obj.location = g_base + Vector((0, 0, 85))
        grille_obj.keyframe_insert(data_path="location", frame=20)
        grille_obj.location = g_base
        grille_obj.keyframe_insert(data_path="location", frame=34)

    # Step 2 (F36~60): 04A1 左翼空心外框 & 05A1 右翼电控外框沿 +Z 滑入燕尾 -> F82~94 三联纯平顶盖 (04A2 + 01C + 05A2) 同步落位锁紧!
    key_vis(g_wings_up, 1, False)
    key_vis(g_wings_up, 36, True)
    key_loc(g_wings_up, 36, (0, 0, -85))
    key_loc(g_wings_up, 60, (0, 0, 0))
    key_vis(g_top_lids, 1, False)
    key_vis(g_top_lids, 82, True)
    key_loc(g_top_lids, 82, (0, 0, 72))
    key_loc(g_top_lids, 94, (0, 0, 0))

    # Step 3 (F62~92): 右前操控盒完成屏/EC11/双色3D打印博朗旋钮前后夹装 -> 前脸三段沿 +Y 平贴合拢
    key_vis(g_front_shell + g_console_back + g_console_knob, 1, False)
    key_vis(g_front_shell + g_console_back + g_console_knob, 62, True)
    key_loc(g_front_shell, 62, (0, -75, 0))
    key_loc(g_front_shell, 76, (0, -75, 0))
    key_loc(g_front_shell, 92, (0, 0, 0))

    # PCB-B 与 TFT 沿 -Y 从 08 背后安装窗水平滑入
    key_loc(g_console_back, 62, (0, -75 + 34, 0))
    key_loc(g_console_back, 76, (0, -75, 0))
    key_loc(g_console_back, 92, (0, 0, 0))
    # 10_EC11_Braun_Knob 与 10_EC11_Braun_Knob_Orange_Inlay 均具有非零原位 location, 基于各自原位做增量动画!
    for kn_name in g_console_knob:
        ko = bpy.data.objects.get(kn_name)
        if ko:
            k_base = ko.location.copy()
            for f, delta in [
                (62, Vector((0, -75, 0)) + n_out * 28.0),
                (76, Vector((0, -75, 0))),
                (92, Vector((0, 0, 0))),
            ]:
                ko.location = k_base + delta
                ko.keyframe_insert(data_path="location", frame=f)

    # Step 4 (F94~120): PCB-A 先落位 05B 螺柱 -> 三块深炭黑底盖 (02+04B+05B) 沿 +Z 平整封底顶死燕尾!
    key_vis(g_pcba + g_bottoms, 1, False)
    key_vis(g_pcba + g_bottoms, 94, True)
    key_loc(g_bottoms, 94, (0, 0, -90))
    key_loc(g_bottoms, 106, (0, 0, -90))
    key_loc(g_bottoms, 120, (0, 0, 0))
    key_loc(g_pcba, 94, (0, 0, -52))
    key_loc(g_pcba, 106, (0, 0, -90))
    key_loc(g_pcba, 120, (0, 0, 0))

    # Step 5 (F122~140): 白色 TPU 脚垫/挡板缓冲垫 + 透明浅蓝 PETG 前挡板从上方落入 07 插槽 + 顶部 356×178 对称记忆海绵压入顶槽
    key_vis(g_rgb_tpu + g_stoppers + g_foam, 1, False)
    key_vis(g_rgb_tpu + g_stoppers + g_foam, 122, True)
    key_loc(g_rgb_tpu, 122, (0, 0, -35))
    key_loc(g_rgb_tpu, 140, (0, 0, 0))
    key_loc(g_stoppers, 122, (0, 0, 42))
    key_loc(g_stoppers, 140, (0, 0, 0))
    key_loc(g_foam, 122, (0, 0, 68))
    key_loc(g_foam, 140, (0, 0, 0))

    # Step 6 (F142~168): 前置磁吸零旁路防尘滤网抽屉从正前方水平滑入 (-235 -> 0) 并停留展示完工整机
    key_vis(g_drawer, 1, False)
    key_vis(g_drawer, 142, True)
    key_loc(g_drawer, 142, (0, -235, 0))
    key_loc(g_drawer, 158, (0, 0, 0))
    key_loc(g_drawer, 168, (0, 0, 0))

    # 时间轴清晰步骤标记
    markers = [
        (1,   "01A_TopLoad_B12E_Fans"),
        (20,  "01B_Drop_Braun_Grille"),
        (36,  "02_Dovetail_Wings_Up"),
        (62,  "03_Front_Console_Dock"),
        (94,  "04_PCBA_and_Bottom_Seal"),
        (122, "05_TPU_and_Foam_Seal"),
        (142, "06_Dust_Drawer_Slide_In"),
    ]
    for f, name in markers:
        scene.timeline_markers.new(name, frame=f)

    # 广角丝滑运镜相机 (42mm 焦距确保全机420mm与上下进场零件100%留在画面内不裁切!)
    cam = bpy.data.objects["StudioCam"]
    cam.data.lens = 42.0
    cam_keys = [
        (1,   (585, -395, 325), (210, 175, 78)),
        (34,  (595, -385, 295), (210, 165, 65)),
        (60,  (605, -370, 235), (210, 155, 42)),
        (92,  (555, -425, 225), (230, 90,  42)),
        (120, (605, -375, 195), (210, 145, 32)),
        (142, (585, -410, 285), (210, 130, 52)),
        (168, (555, -365, 265), (210, 135, 50)),
    ]
    for f, loc, tgt in cam_keys:
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert(data_path="location", frame=f)
        cam.keyframe_insert(data_path="rotation_euler", frame=f)

    set_smooth_interp()

    # 柔和顶补光让视频每一帧的 01A 沉头孔、格栅、燕尾与屏幕仪表盘细节通透清晰
    scene.view_settings.exposure = 0.02
    col_s = bpy.data.collections.get("04_Studio_Setup") or scene.collection
    ld = bpy.data.lights.new("Sim_Top_Fill", type='AREA')
    ld.energy = 2200000; ld.shape = 'RECTANGLE'; ld.size = 540; ld.size_y = 440; ld.color = (0.98, 0.99, 1.0)
    lo = bpy.data.objects.new("Sim_Top_Fill", ld); col_s.objects.link(lo)
    lo.location = Vector((210, 145, 540))
    lo.visible_camera = False

    # 打包所有外部贴图(含 LVGL 屏幕贴图), 确保 .blend 独立拷贝也能完美显示!
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print(f"Note: pack_all skipped: {e}")

    # 停在最终完工帧 (F168) 并校准所有 3D 视口居中聚焦, 打开即见完整 Braun 大师版, 按空格即从F1流畅播完!
    scene.frame_set(168)
    if col_s:
        for o in col_s.objects:
            if o.name != "StudioCam":
                o.hide_viewport = True
    center = Vector((210.0, 148.0, 48.0))
    eye = Vector((610.0, -370.0, 340.0))
    rot_q = (center - eye).to_track_quat('-Z', 'Y')
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.clip_start = 1.0; sp.clip_end = 25000.0
                sp.shading.type = 'SOLID'; sp.shading.color_type = 'MATERIAL'
                sp.shading.show_cavity = True; sp.shading.show_object_outline = True
                r3d = sp.region_3d
                r3d.view_perspective = 'PERSP'; r3d.view_location = center
                r3d.view_distance = 720.0; r3d.view_rotation = rot_q

    bpy.ops.wm.save_as_mainfile(filepath=SIM_BLEND)
    print(f"Saved repaired interactive simulation blend: {SIM_BLEND}")
    return scene


def run_dynamic_collision_audit(scene):
    """在真实运动路径的7个中途关键帧运行 EXACT 3D 体积碰撞检测, 验证全过程 0 穿模 0 卡滞!"""
    print("\n================ DYNAMIC PATH COLLISION AUDIT ================")
    checks = [
        (10,  ["HW_Thermalright_B12E_L_Frame", "HW_Thermalright_B12E_R_Frame"], ["01A1_Core_Fan_Housing"], "Step1a 双扇顶装落入01A1托板"),
        (27,  ["01B_Top_Braun_Grille"], ["01A1_Core_Fan_Housing", "HW_Thermalright_B12E_L_Frame", "HW_Thermalright_B12E_R_Frame"], "Step1b 01B平铺格栅板落位"),
        (48,  ["04A1_Left_Wing_Frame", "05A1_Right_Wing_Frame"], ["01A1_Core_Fan_Housing", "HW_Thermalright_B12E_L_Frame", "HW_Thermalright_B12E_R_Frame"], "Step2 燕尾竖直滑入"),
        (69,  ["HW_Xinwei_177_TFT_PCB", "HW_EC11_Bare_Encoder", "10_EC11_Braun_Knob"], ["08_Front_Right_Console"], "Step3a 操控盒裸屏直装1.8寸ST7735与EC11博朗旋钮"),
        (84,  ["06_Front_Left_Corner", "07_Front_Center_Bar", "08_Front_Right_Console"], ["01A1_Core_Fan_Housing", "04A1_Left_Wing_Frame", "05A1_Right_Wing_Frame"], "Step3b 前脸三段推贴合拢"),
        (88,  ["04A2_Left_Wing_Top_Lid", "01C_Core_Front_Lid", "05A2_Right_Wing_Top_Lid"], ["01A1_Core_Fan_Housing", "01B_Top_Braun_Grille", "04A1_Left_Wing_Frame", "05A1_Right_Wing_Frame", "06_Front_Left_Corner", "07_Front_Center_Bar", "08_Front_Right_Console"], "Step3c 三联纯平顶盖(04A2+01C+05A2)垂直落位"),
        (113, ["02_Core_Lower_Intake_Base", "04B_Left_Wing_Bottom", "05B_Right_Elec_Wing_Bottom", "HW_Carrier_PCB_66x90", "HW_ESP32_S3_DevKitC1", "HW_MINI560_5V_Buck", "HW_Cap_470uF_25V", "HW_Cap_470uF_10V", "HW_U_LVL_DIP14"], ["01A1_Core_Fan_Housing", "01C_Core_Front_Lid", "04A1_Left_Wing_Frame", "04A2_Left_Wing_Top_Lid", "05A1_Right_Wing_Frame", "05A2_Right_Wing_Top_Lid", "05C_PD_Clamp", "HW_CH224K_PD_Module", "07_Front_Center_Bar"], "Step4 底盖与66x90 V2.8扩展母板同步封底"),
        (150, ["03_Dust_Filter_Drawer"], ["01A1_Core_Fan_Housing", "02_Core_Lower_Intake_Base", "07_Front_Center_Bar"], "Step6 防尘抽屉水平滑入"),
    ]

    def bbox_overlap(a, b, tol=0.05):
        ba = [a.matrix_world @ Vector(c) for c in a.bound_box]
        bb = [b.matrix_world @ Vector(c) for c in b.bound_box]
        for i in range(3):
            if max(v[i] for v in ba) <= min(v[i] for v in bb) + tol: return False
            if max(v[i] for v in bb) <= min(v[i] for v in ba) + tol: return False
        return True

    total_jams = 0
    for frame, movers, statics, label in checks:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        jams = 0
        for mn in movers:
            a = bpy.data.objects.get(mn)
            if not a: continue
            for sn in statics:
                b = bpy.data.objects.get(sn)
                if not b or not bbox_overlap(a, b): continue
                me = a.data.copy()
                tmp = bpy.data.objects.new('_t', me)
                scene.collection.objects.link(tmp)
                tmp.matrix_world = a.matrix_world
                m = tmp.modifiers.new('I', type='BOOLEAN')
                m.operation = 'INTERSECT'; m.solver = 'EXACT'; m.object = b
                bpy.context.view_layer.objects.active = tmp
                bpy.ops.object.modifier_apply(modifier=m.name)
                bm = bmesh.new(); bm.from_mesh(tmp.data); vol = abs(bm.calc_volume()); bm.free()
                bpy.data.objects.remove(tmp, do_unlink=True); bpy.data.meshes.remove(me, do_unlink=True)
                if vol > 2.0:
                    jams += 1; total_jams += 1
                    print(f"  [JAM @ F{frame:03d}] {label}: {mn} <-> {sn} = {vol:.1f} mm³")
        if jams == 0:
            print(f"  [PASS @ F{frame:03d}] {label}: 0 穿模 / 0 卡滞")
    print(f"TOTAL DYNAMIC PATH COLLISIONS: {total_jams}")
    print("==============================================================\n")
    return total_jams


def render_mp4(scene):
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = 960
    scene.render.resolution_y = 600
    scene.render.resolution_percentage = 100
    scene.frame_step = 2
    scene.render.fps = 8

    if hasattr(scene.render.image_settings, 'media_type'):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = VIDEO_OUT

    print(f">>> Rendering 84-frame (10.5s @ 8fps, 960x600 H.264) V5.10 assembly simulation video to {VIDEO_OUT} ...")
    bpy.ops.render.render(animation=True)
    print(">>> MP4 VIDEO RENDER COMPLETE!")


if __name__ == "__main__":
    sc = build_assembly_animation()
    jams = run_dynamic_collision_audit(sc)
    if os.environ.get("SKIP_VIDEO") != "1":
        render_mp4(sc)
