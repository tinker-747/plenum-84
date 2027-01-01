import bpy
import bmesh
import addon_utils
import math
import os
import struct
from mathutils import Vector, Matrix, Euler

# ==============================================================================
# 拯救者 R9000P 2023 及 15.6/16寸游戏本 风压式散热器 — V5 迪特·拉姆斯 (Dieter Rams / Braun) 大师版
# 设计原则: "Less, but better" (少，但更好)
#   1. 100% 绝对中轴对称: 左翼 86mm + 核心一体风腔 248mm + 右翼 86mm = 总宽 420.0mm (中心 X=210.0)
#      - 356×178mm 超宽海绵密封框左右距外缘严格各留 32.0mm, 双 B12E 与左右扩压槽 100% 镜像对称!
#   2. Braun 复古极简功能主义视觉语言:
#      - 上暖灰白 (Braun Warm Light Grey) + 下深石墨炭黑 (Anthracite) 双层悬浮机身
#      - 经典博朗橙 (Braun Orange #E85A1B) 点睛: CNC 旋钮顶面刻线 + LVGL 瑞士网格仪表 UI + 左侧状态点
#      - 秩序精密格栅: 顶面平行流线整流格栅、左右翼长圆跑道形百叶进风、左前板 6×4 Braun 经典圆孔点阵(内藏SHT40温感)
#      - 外轮廓温润 R6 竖棱圆角, 所有拼接面与水平分型面 (Z=35) 严格 100% 平整无倒角!
#   3. 全机工程与 256×256 FDM 打印底线:
#      - 全部 12 份 STL 严格 ≤ 248.0×244.0 mm, 0 非流形边, 静态+动态全路径 0 穿模, 全机螺丝刀可达免胶水
#      - 100% 零旁路防尘 (进风 Z=10.5..24.0 < 滤网 Z=31.0), 15,500mm²+ 超大进风, 兼容 10mm COB 软灯带
# ==============================================================================

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
STL_DIR = os.path.join(OUT_DIR, "stl")
RENDER_DIR = os.path.join(OUT_DIR, "renders")
os.makedirs(STL_DIR, exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)

# --- X 轴: 100% 绝对镜像对称 (86 + 248 + 86 = 420.0 mm, 中心 X_CENTER = 210.0) ---
X_WING = 86.0
X_CORE = 248.0
X_TOTAL = X_WING * 2.0 + X_CORE  # 420.0
X_CENTER = X_TOTAL / 2.0         # 210.0

X0 = 0.0
X1 = X_WING                      # 86.0
X2 = X_WING + X_CORE             # 334.0
X3 = X_TOTAL                     # 420.0

# --- Y 轴: 精准适配 R9000P 2023 (前段 52 + 主段 244 = 296.0 mm) ---
Y_SLOPE_END = 40.0
Y_FRONT = 52.0
Y_MAIN = 244.0
Y_TOTAL = Y_FRONT + Y_MAIN       # 296.0

# --- Z 轴 ---
Z_FOOT = 6.0
Z_BASE_BOT = 6.0
Z_FRONT_KNEE = 14.0
Z_SPLIT = 35.0                   # 上下双色水平平整分型面 (严禁倒角!)
Z_FRONT_TOP = 54.0               # 45°斜切前脸 (dY=40, dZ=40)
TILT_DEG = 9.5
TAN_TILT = math.tan(math.radians(TILT_DEG))
COS_TILT = math.cos(math.radians(TILT_DEG))

WALL = 2.5                       # V5.3: 01A 侧壁 2.5mm (6墙挤出+左右翼外贴夹持), 风扇腔净宽放宽至 243.0mm 防PETG收缩!
TOP_THICK = 3.5
BOT_THICK = 3.0

# 双利民 TL-B12 EXTREM (严格关于 (210.0, 205.0) 双轴居中对称! V5.3: 净空 243.0×122.0mm, 放宽PETG收缩+胶垫公差!)
FAN_SIZE = 120.0
FAN_THICK = 25.6
FAN_PLATE_T = 5.0                # 贴床水平风扇安装托板厚 5.0mm (Z=35..40), 45°自支撑锥面沉头孔, 100% 彻底零支撑!
FAN_Z_BOT = Z_SPLIT + FAN_PLATE_T  # 40.0
FAN_Y_CENTER = 205.0             # 与 356×178 海绵框中心 (210.0, 205.0) 100% 同心! 风扇腔 Y: 144.0..266.0 (深122.0mm!)
FAN1_X = X_CENTER - 60.7         # 149.3 (左缝0.8mm + 扇间1.4mm + 右缝0.8mm = 总余量3.0mm, 中心距 121.4mm!)
FAN2_X = X_CENTER + 60.7         # 270.7
FAN_HOLE_PITCH = 105.0
DOVETAIL_YS = (104.0, 286.0)     # 彻底避开风扇腔与M3孔, 0 干涉!

# 全机底壳统一 M3×16 紧固孔位 (全部嵌入实心墙体/实心螺柱, 避开抽屉/COB灯槽/TPU脚垫/侧百叶/PCB-A!)
CORE_M3_PTS = [
    (X1 + 6.5, Y_FRONT + 10.0), (X2 - 6.5, Y_FRONT + 10.0),
    (X1 + 6.5, 117.5),          (X2 - 6.5, 117.5),
    (X1 + 6.5, 273.0),          (X2 - 6.5, 273.0),
]
LEFT_WING_M3_PTS = [
    (78.0, 62.0),
    (23.0, 117.0), (74.0, 117.0),
    (23.0, 271.0), (74.0, 271.0),
]
RIGHT_WING_M3_PTS = [
    (345.0, 62.0),  (397.0, 62.0),
    (345.0, 167.0), (397.0, 167.0),
    (345.0, 271.0),
]

# 前壁 4 段 Braun 跑道形进风窗 X 中心 (单窗宽46mm×高12mm, 3根8mm落地竖筋消除221mm超长桥, 02与07严格对齐!)
FRONT_VENT_XS = (129.0, 183.0, 237.0, 291.0)
FRONT_VENT_W = 46.0
FRONT_VENT_H = 12.0
VENT_Z_CENTER = 16.5             # 进风窗 Z=10.5..22.5, 留足 2.8mm 实体托梁(22.5..25.3) 且 100% 低于滤网 Z=31.2!

# 独立平铺免支撑格栅顶盖 01B 尺寸 (中心(210.0, 205.0)完全同心! 前后各坐落在 8.3mm 实体厚承托阶梯上, STL自动放平Z=0!)
GRILLE_X0 = X1 + 2.3             # 88.3 (宽 243.4mm, 沉台87.95..332.05与风扇腔88.5..331.5错开0.55mm零共面!)
GRILLE_X1 = X2 - 2.3             # 331.7
GRILLE_Y0 = 136.0
GRILLE_Y1 = 274.0
GRILLE_THICK = 3.5

# 风扇过线口 (V5.6: 扩宽至 18.0 × 8.5 mm, 轻松穿过 2×4-Pin PWM + 2×3-Pin ARGB 四根风扇线束与插头, 位于风扇顶面之上且严格低于05A顶壁!)
CABLE_Y0, CABLE_Y1 = 247.5, 265.5
CABLE_Z0, CABLE_Z1 = 65.6, 74.1

# 左右顶面扩压槽 Y 范围 (精确对齐 120mm 双扇出风区, 宽 320mm × 深 120mm 完全覆盖 R9000P 320×100mm 进风口!)
SPREAD_Y0, SPREAD_Y1 = 145.0, 265.0

# 超宽 356×178 mm 记忆海绵密封框 (X: 32..388, 左右距边缘严格各留 32.0mm, 100% 绝对居中对称!)
SEAL_W = 356.0
SEAL_X0 = X_CENTER - SEAL_W / 2.0  # 32.0
SEAL_X1 = X_CENTER + SEAL_W / 2.0  # 388.0
SEAL_Y0 = 116.0
SEAL_Y1 = 294.0
GROOVE_W = 15.4
GROOVE_D = 1.8

# 左右顶面扩压槽 (严格镜像对称, 各宽 36.0mm: 左 50..86, 右 334..370)
SPREAD_L0, SPREAD_L1 = 50.0, X1
SPREAD_R0, SPREAD_R1 = X2, 370.0

# 右电控翼 (X=334..420, 中心 377.0) — V5.22 Type-C PD 12V 诱骗器 (CH224K 23×11mm) + V2.8/V2.9 扩展母板!
#   - 后壁: 单层贯通 14.0×7.5mm 博朗跑道孔 (顶部仅 6.5mm 短桥, 100% 零支撑!) + 贴床 Z=35 宽裕 U 槽 (12.0×24.0mm)
#           + 中央 4.2mm 实心防推挡柱 + 双出线槽 + 2×圆角 M2×3 热熔柱 + 05C_PD_Clamp 微型压条 (压住金属Type-C壳!)
#   - 05B 底盖: 4 颗高 3.0mm 的 M3 热熔螺柱 (精确整数孔距 58.0 × 82.0 mm, 直装 66.0 × 90.0 mm 扩展母板!)
PCBA_CX = X2 + X_WING / 2.0      # 377.0
PD_FLOOR_Z = Z_SPLIT + 3.5       # 38.5 (3.5mm 实心贴床底座, 零支撑!)
PD_PCB_W = 12.0                  # 11.0mm PCB + 1.0mm 宽松公差 (单边 +0.5mm)
PD_PCB_L = 24.0                  # 23.0mm PCB + 1.0mm 宽松公差
PD_Y_FRONT = 294.5               # Type-C 端面距后表面仅 1.5mm, 任何粗头 100W 线直插到底!
PD_Y_BACK = PD_Y_FRONT - PD_PCB_L  # 270.5 (距前方主板 Y=264.0 留足 +6.5mm 焊线净空!)
PD_USBC_ZC = PD_FLOOR_Z + 1.6 + 1.63  # 41.73 (标准 1.6mm 板 + 3.26mm Type-C 金属壳中心)
PD_WALL_TOP = 44.2               # 0.84mm 高于 43.36mm Type-C 顶面
PD_M2_PITCH = 21.0
PD_M2_Y = 286.0
PD_M2_XS = (PCBA_CX - PD_M2_PITCH / 2.0, PCBA_CX + PD_M2_PITCH / 2.0)  # 366.5, 387.5
CARRIER_X0, CARRIER_X1 = 345.0, 411.0
CARRIER_Y0, CARRIER_Y1 = 174.0, 264.0
CARRIER_STANDOFF_H = 3.0
CARRIER_M3_PTS = [
    (349.0, 178.0), (407.0, 178.0),
    (349.0, 260.0), (407.0, 260.0),
]

# 右前 45° 操控盒 (X: 334..420, 宽 86.0mm — V5.10 适配 1.8" ST7735 屏 56.0×35.0mm / 51.0×30.0mm 孔距, 裸屏直装!)
CONSOLE_MID_Y = 20.0
CONSOLE_MID_Z = 34.0
SCREEN_WIN_W = 35.4
SCREEN_WIN_H = 28.4
CONSOLE_SCR_X = X2 + 30.8        # 364.8 (有效显示区 A.A 35.04×28.03 居中于视窗, 左右视觉间距极均衡!)
CONSOLE_TFT_PCB_X = CONSOLE_SCR_X + 2.57  # 367.37 (Pin1~8朝左远离EC11; 补偿 1.8" 有效区向排针端偏心 2.57mm! PCB占 339.37..395.37, 左余1.97mm, 右距EC11余2.43mm!)
CONSOLE_KNOB_X = X2 + 70.0       # 404.0 (裸EC11 12.4×12.4占 397.8..410.2, Ø20博朗旋钮占 394.0..414.0黄金间距, 距右倒角留2.8mm纯平边!)

# 01A1 核心风腔前舱无底板拆盖参数 (V5.20: 01A1 无底板贯通前舱 + 01C 纯平内嵌前盖板, 左-中-右三段顶面 0 台阶纹统一!)
CORE_LID_T = 6.5
CORE_LID_X0 = X1 + 8.0           # 94.0
CORE_LID_X1 = X2 - 8.0           # 326.0
CORE_LID_Y0 = Y_FRONT + 12.0     # 64.0 (与左右翼 04A2 / 05A2 前缘拼缝一线齐平!)
CORE_LID_Y1 = 131.0              # 落于前海绵槽 Y=116.0..131.4 正下方 0.4mm 内 -> 记忆海绵 100% 压死封缝零漏风!
CORE_LID_CLR = 0.20
CORE_LID_M3_PTS = [
    (99.5, 74.0),  (320.5, 74.0),
    (99.5, 102.0), (320.5, 102.0),
]

# 前部抽拉防尘抽屉 (居中于 X=210.0, 宽 220mm -> X: 100..320)
DRAWER_X0 = X_CENTER - 110.0     # 100.0
DRAWER_X1 = X_CENTER + 110.0     # 320.0


def z_top(y):
    return Z_FRONT_TOP + (y - Y_SLOPE_END) * TAN_TILT


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable('cycles', default_set=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.001
    scene.unit_settings.length_unit = 'MILLIMETERS'


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


# ==============================================================================
# 迪特·拉姆斯 (Braun) 经典配色材质系统 (视口 diffuse_color 与渲染 100% 同步!)
# ==============================================================================
def make_pbr_mat(name, color, metallic=0.0, roughness=0.45, alpha=1.0,
                 transmission=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (color[0], color[1], color[2], alpha)
    mat.metallic = metallic
    mat.roughness = roughness
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if 'Alpha' in bsdf.inputs:
        bsdf.inputs['Alpha'].default_value = alpha
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = transmission
    if emission is not None and 'Emission Color' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = (emission[0], emission[1], emission[2], 1.0)
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def generate_braun_lvgl_ui(filepath):
    """迪特·拉姆斯 / 博朗瑞士网格风 LVGL 仪表盘贴图 (纯黑底 + 暖白刻度 + Braun标志性亮橙色高亮)"""
    import zlib
    W, H = 320, 256
    buf = bytearray(W * H * 4)

    def set_px(x, y, r, g, b, a=255):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 4
            buf[i] = r; buf[i+1] = g; buf[i+2] = b; buf[i+3] = a

    def fill_rect(x0, y0, w, h, col):
        r, g, b = col
        for yy in range(max(0, y0), min(H, y0 + h)):
            for xx in range(max(0, x0), min(W, x0 + w)):
                set_px(xx, yy, r, g, b)

    def draw_ring(cx, cy, r_out, r_in, col, start_deg=135, end_deg=405):
        r, g, b = col
        for yy in range(int(cy - r_out - 1), int(cy + r_out + 2)):
            for xx in range(int(cx - r_out - 1), int(cx + r_out + 2)):
                dx, dy = xx - cx, yy - cy
                d2 = dx*dx + dy*dy
                if r_in*r_in <= d2 <= r_out*r_out:
                    ang = (math.degrees(math.atan2(dy, dx)) + 360.0) % 360.0
                    if ang < 90:
                        ang += 360.0
                    if start_deg <= ang <= end_deg:
                        set_px(xx, yy, r, g, b)

    FONT = {
        '0': ["01110","10001","10011","10101","11001","10001","01110"],
        '1': ["00100","01100","00100","00100","00100","00100","01110"],
        '2': ["01110","10001","00001","00110","01000","10000","11111"],
        '3': ["11110","00001","00001","01110","00001","00001","11110"],
        '4': ["00010","00110","01010","10010","11111","00010","00010"],
        '5': ["11111","10000","11110","00001","00001","10001","01110"],
        '6': ["01110","10000","11110","10001","10001","10001","01110"],
        '7': ["11111","00001","00010","00100","01000","01000","01000"],
        '8': ["01110","10001","10001","01110","10001","10001","01110"],
        '9': ["01110","10001","10001","01111","00001","00010","01100"],
        'A': ["01110","10001","10001","11111","10001","10001","10001"],
        'C': ["01110","10001","10000","10000","10000","10001","01110"],
        'I': ["01110","00100","00100","00100","00100","00100","01110"],
        'M': ["10001","11011","10101","10001","10001","10001","10001"],
        'N': ["10001","11001","10101","10011","10001","10001","10001"],
        'O': ["01110","10001","10001","10001","10001","10001","01110"],
        'P': ["11110","10001","10001","11110","10000","10000","10000"],
        'R': ["11110","10001","10001","11110","10100","10010","10001"],
        'T': ["11111","00100","00100","00100","00100","00100","00100"],
        'U': ["10001","10001","10001","10001","10001","10001","01110"],
        '%': ["11001","11010","00100","01000","10110","00110","00000"],
        '°': ["01100","10010","01100","00000","00000","00000","00000"],
        ' ': ["00000"]*7,
    }

    def draw_text(x, y, text, scale, col):
        cx = x
        for ch in text:
            glyph = FONT.get(ch, FONT[' '])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == '1':
                        fill_rect(cx + gx*scale, y + gy*scale, scale, scale, col)
            cx += 6 * scale

    # Braun 暗炭黑仪表面板
    fill_rect(0, 0, W, H, (12, 13, 15))
    # 极简瑞士网格分割线
    fill_rect(16, 46, W - 32, 2, (42, 44, 48))
    fill_rect(162, 58, 2, 148, (42, 44, 48))
    fill_rect(16, 214, W - 32, 2, (42, 44, 48))

    # 顶栏: Braun 复古绿点 + AUTO 标签 + 型号
    fill_rect(18, 18, 12, 12, (72, 210, 130))
    draw_text(38, 17, "AUTO", 2, (238, 236, 228))
    draw_text(196, 17, "R9000P", 2, (150, 152, 156))

    # 左侧: Braun 标志性橙色弧形刻度表盘 (68% / 2140 RPM)
    draw_ring(88, 134, 60, 50, (38, 40, 44), 135, 405)
    draw_ring(88, 134, 60, 50, (245, 98, 26), 135, 322)
    draw_text(52, 116, "68", 4, (248, 246, 240))
    draw_text(104, 128, "%", 2, (245, 98, 26))
    draw_text(54, 168, "2140", 2, (165, 166, 170))

    # 右侧: 极简瑞士排版温度读数
    draw_text(180, 68, "CPU", 2, (145, 146, 150))
    draw_text(180, 90, "64°C", 4, (245, 98, 26))
    draw_text(180, 146, "IN", 2, (145, 146, 150))
    draw_text(180, 168, "23°C", 3, (232, 230, 224))

    # 底部: 极细 Braun 橙色线性刻度条
    for seg in range(18):
        col = (245, 98, 26) if seg < 12 else (40, 42, 46)
        fill_rect(18 + seg * 16, 228, 12, 10, col)

    def png_chunk(ctype, data):
        c = ctype + data
        return struct.pack('>I', len(data)) + c + struct.pack('>I', zlib.crc32(c) & 0xffffffff)

    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y*W*4:(y+1)*W*4])
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 6, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + png_chunk(b'IHDR', ihdr) + png_chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + png_chunk(b'IEND', b'')
    with open(filepath, 'wb') as f:
        f.write(png)


def make_screen_mat(name, img_path):
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (0.12, 0.08, 0.05, 1.0)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.015, 0.015, 0.018, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.08
    bsdf.inputs['Emission Strength'].default_value = 3.0
    tex = nodes.new('ShaderNodeTexImage')
    img = bpy.data.images.load(img_path)
    img.pack()
    tex.image = img
    links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return mat


def make_ice_blue_petg_mat(name="PETG_Translucent_LightBlue"):
    """V5.16 冰川透明浅蓝 PETG (视口 diffuse_color 与 Cycles 渲染严格一致!)"""
    mat = bpy.data.materials.new(name=name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (0.56, 0.84, 0.99, 0.85)
    mat.metallic = 0.0
    mat.roughness = 0.22
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.56, 0.84, 0.99, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Roughness'].default_value = 0.22
    bsdf.inputs['IOR'].default_value = 1.57
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.86
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 0.42
        bsdf.inputs['Coat Roughness'].default_value = 0.08
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.55
    vol = nodes.new('ShaderNodeVolumeAbsorption')
    vol.inputs['Color'].default_value = (0.45, 0.79, 0.98, 1.0)
    vol.inputs['Density'].default_value = 0.020
    links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    links.new(vol.outputs['Volume'], out.inputs['Volume'])
    return mat


def create_materials():
    ui_png = os.path.join(OUT_DIR, "lvgl_ui_preview.png")
    generate_braun_lvgl_ui(ui_png)
    return {
        # Braun 经典暖灰白 (Warm Light Grey / Atelier Off-White) — 上半主体
        "braun_shell": make_pbr_mat("Braun_Warm_Light_Grey", (0.64, 0.625, 0.595), metallic=0.02, roughness=0.44),
        # V5.16 冰川透明浅蓝 PETG — 下半底座 (02/03/04B/05B)、前挡板外壳 (11) 与博朗旋钮本体 (10)!
        "ice_blue_petg": make_ice_blue_petg_mat("PETG_Translucent_LightBlue"),
        # Braun 经典深石墨炭黑 (保留给硬件参考件 ESP32/DIP-14)
        "braun_dark": make_pbr_mat("Braun_Anthracite_Dark", (0.048, 0.050, 0.055), metallic=0.05, roughness=0.42),
        # Braun 标志性亮橙色 (Dieter Rams Signature Orange #E85A1B) — 点睛细节
        "braun_orange": make_pbr_mat("Braun_Signature_Orange", (0.85, 0.16, 0.02), metallic=0.05, roughness=0.32),
        # V5.16 白色 95A TPU 软胶 — 底脚垫、前挡板内嵌缓冲垫与过线塞 (09)
        "tpu_white": make_pbr_mat("TPU_95A_Matte_White", (0.88, 0.89, 0.90), metallic=0.0, roughness=0.66),
        "tpu_black": make_pbr_mat("TPU_95A_Charcoal", (0.025, 0.026, 0.028), metallic=0.0, roughness=0.80),
        # 顶部记忆海绵密封圈 (深炭灰微孔泡棉)
        "foam": make_pbr_mat("Memory_Foam_Charcoal", (0.032, 0.033, 0.036), metallic=0.0, roughness=0.95),
        # 利民 B12E 风扇
        "fan_frame": make_pbr_mat("Thermalright_B12E_Frame", (0.042, 0.044, 0.048), metallic=0.05, roughness=0.38),
        "fan_blade": make_pbr_mat("Thermalright_B12E_Blade", (0.11, 0.115, 0.125), metallic=0.14, roughness=0.30),
        # Braun 经典哑光黑阳极氧化旋钮 (顶配橙色指针线!)
        "cnc_knob": make_pbr_mat("Braun_Matte_Black_Knob", (0.045, 0.048, 0.052), metallic=0.85, roughness=0.28),
        "pcb_dark": make_pbr_mat("PCB_Matte_Black", (0.015, 0.055, 0.035), metallic=0.15, roughness=0.35),
        "pcb_blue": make_pbr_mat("PCB_Xinwei_Blue", (0.025, 0.14, 0.42), metallic=0.15, roughness=0.34),
        "metal_silver": make_pbr_mat("Metal_Brushed_Aluminum", (0.76, 0.78, 0.80), metallic=0.95, roughness=0.22),
        "acrylic_smoke": make_pbr_mat("Acrylic_Smoked_Glass", (0.015, 0.016, 0.018), metallic=0.0, roughness=0.04,
                                      alpha=0.18, transmission=0.88),
        "screen_ui": make_screen_mat("TFT_177_Braun_UI", ui_png),
        "mesh_filter": make_pbr_mat("Nylon_Dust_Mesh", (0.04, 0.042, 0.045), metallic=0.0, roughness=0.72),
        # 3D 工程尺寸标注专用高对比博朗橙发光材质 (视口与渲染均极其清晰, 不参与STL导出!)
        "cad_dim": make_pbr_mat("CAD_Dimension_Orange", (0.95, 0.34, 0.06), metallic=0.0, roughness=0.35,
                                emission=(1.0, 0.38, 0.08), emission_strength=2.2),
        "cad_dim_sub": make_pbr_mat("CAD_Dimension_Cyan", (0.20, 0.78, 0.92), metallic=0.0, roughness=0.35,
                                    emission=(0.25, 0.82, 0.98), emission_strength=2.0),
    }


# ==============================================================================
# Bmesh 精确基本体与逐体 EXACT 布尔工具
# ==============================================================================
def create_mesh_obj(name, bm, col, mat=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, col)
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def bm_box(x0, x1, y0, y1, z0, z1):
    bm = bmesh.new()
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)]:
        bm.faces.new([verts[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_rounded_rect_z(x0, x1, y0, y1, z0, z1, r, segs=12):
    """沿 Z 轴拉伸的 XY 圆角矩形实体 (0 悬垂、单壳水密, 用于圆角热熔柱与微型压条!)"""
    r = min(r, (x1 - x0) / 2.0 - 1e-4, (y1 - y0) / 2.0 - 1e-4)
    corners = [
        (x1 - r, y0 + r, -math.pi / 2.0, 0.0),
        (x1 - r, y1 - r, 0.0, math.pi / 2.0),
        (x0 + r, y1 - r, math.pi / 2.0, math.pi),
        (x0 + r, y0 + r, math.pi, 1.5 * math.pi),
    ]
    pts = []
    for cx, cy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * i / segs
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if not pts or (p[0] - pts[-1][0])**2 + (p[1] - pts[-1][1])**2 > 1e-6:
                pts.append(p)
    if (pts[0][0] - pts[-1][0])**2 + (pts[0][1] - pts[-1][1])**2 < 1e-6:
        pts.pop()
    bm = bmesh.new()
    vb = [bm.verts.new((x, y, z0)) for (x, y) in pts]
    vt = [bm.verts.new((x, y, z1)) for (x, y) in pts]
    bm.faces.new(list(reversed(vb)))
    bm.faces.new(vt)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vb[i], vb[j], vt[j], vt[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_wedge_y(x0, x1, y0, y1, z_bot, z_top_y0, z_top_y1):
    bm = bmesh.new()
    verts = [
        bm.verts.new((x0, y0, z_bot)), bm.verts.new((x1, y0, z_bot)),
        bm.verts.new((x1, y1, z_bot)), bm.verts.new((x0, y1, z_bot)),
        bm.verts.new((x0, y0, z_top_y0)), bm.verts.new((x1, y0, z_top_y0)),
        bm.verts.new((x1, y1, z_top_y1)), bm.verts.new((x0, y1, z_top_y1)),
    ]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)]:
        bm.faces.new([verts[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_front_console_prism(x0, x1):
    bm = bmesh.new()
    prof = [
        (0.0, Z_BASE_BOT),
        (Y_FRONT, Z_BASE_BOT),
        (Y_FRONT, z_top(Y_FRONT)),
        (Y_SLOPE_END, Z_FRONT_TOP),
        (0.0, Z_FRONT_KNEE),
    ]
    vL = [bm.verts.new((x0, y, z)) for (y, z) in prof]
    vR = [bm.verts.new((x1, y, z)) for (y, z) in prof]
    bm.faces.new(list(reversed(vL)))
    bm.faces.new(vR)
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new([vL[i], vL[j], vR[j], vR[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_cylinder(center, radius, depth, segments=48, rot_euler=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segments,
        radius1=radius, radius2=radius, depth=depth,
    )
    mat = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_revolved_hole(cx, cy, profile_rz, segments=24):
    """生成带45°自支撑锥面过渡的旋转体沉头孔刀具 (100%水密流形 + FDM底面打沉头彻底零悬空拉丝!)"""
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            ring.append(bm.verts.new((cx + r * math.cos(ang), cy + r * math.sin(ang), z)))
        rings.append(ring)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_stadium_x(x0, x1, y_center, z_center, height, length_y):
    """沿 X 轴贯通的 Braun 经典长圆跑道形进风槽 (两端半圆弧, 极佳的工业秩序美学 & FDM 免支撑桥接!)"""
    r = height / 2.0
    straight = max(0.5, length_y - height)
    segs = 12
    pts_yz = []
    for i in range(segs + 1):
        a = -math.pi/2 + math.pi * i / segs
        pts_yz.append((y_center + straight/2 + r * math.cos(a), z_center + r * math.sin(a)))
    for i in range(segs + 1):
        a = math.pi/2 + math.pi * i / segs
        pts_yz.append((y_center - straight/2 + r * math.cos(a), z_center + r * math.sin(a)))
    bm = bmesh.new()
    v0 = [bm.verts.new((x0, y, z)) for (y, z) in pts_yz]
    v1 = [bm.verts.new((x1, y, z)) for (y, z) in pts_yz]
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    n = len(pts_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v0[i], v0[j], v1[j], v1[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_stadium_y(x_center, y0, y1, z_center, height, width_x):
    """沿 Y 轴贯通的 Braun 经典长圆跑道形前进风窗 (单跨短桥 ~34mm + 两端半圆弧, 100% 彻底免支撑!)"""
    r = height / 2.0
    straight = max(0.5, width_x - height)
    segs = 12
    pts_xz = []
    for i in range(segs + 1):
        a = -math.pi/2 + math.pi * i / segs
        pts_xz.append((x_center + straight/2 + r * math.cos(a), z_center + r * math.sin(a)))
    for i in range(segs + 1):
        a = math.pi/2 + math.pi * i / segs
        pts_xz.append((x_center - straight/2 + r * math.cos(a), z_center + r * math.sin(a)))
    bm = bmesh.new()
    v0 = [bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
    v1 = [bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    n = len(pts_xz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([v0[i], v1[i], v1[j], v0[j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_screw_pocket(cx, y0, y_flat1, z0, z1, width=16.0):
    """底部敞开式 45° 自支撑斜坡螺丝刀口袋 (Y: y0..y_flat1 平顶 + y_flat1..y_flat1+(z1-z0) 精确 45° 斜坡出口, 100%免支撑且螺丝刀/内六角 10° 轻松直插!)"""
    ramp_len = z1 - z0
    y_end = y_flat1 + ramp_len
    prof_yz = [
        (y0, z0 - 1.0),
        (y_end + 1.0, z0 - 1.0),
        (y_end, z0),
        (y_flat1, z1),
        (y0, z1),
    ]
    bm = bmesh.new()
    vL = [bm.verts.new((cx - width / 2.0, y, z)) for (y, z) in prof_yz]
    vR = [bm.verts.new((cx + width / 2.0, y, z)) for (y, z) in prof_yz]
    bm.faces.new(list(reversed(vL)))
    bm.faces.new(vR)
    for i in range(len(prof_yz)):
        j = (i + 1) % len(prof_yz)
        bm.faces.new([vL[i], vL[j], vR[j], vR[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_oriented_box(center, size_xyz, rot_euler=(0, 0, 0)):
    sx, sy, sz = size_xyz
    bm = bm_box(-sx/2, sx/2, -sy/2, sy/2, -sz/2, sz/2)
    mat = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_dovetail_y(x_face, y_center, z0, z1, direction=1, width_base=8.0, width_tip=11.0, depth=4.5, clearance=0.0):
    bm = bmesh.new()
    wb = width_base / 2.0 + clearance
    wt = width_tip / 2.0 + clearance
    d = depth + clearance
    x_in = x_face - direction * 0.6
    x_out = x_face + direction * d
    pts = [
        (x_in, y_center - wb), (x_face, y_center - wb),
        (x_out, y_center - wt), (x_out, y_center + wt),
        (x_face, y_center + wb), (x_in, y_center + wb),
    ]
    vB = [bm.verts.new((x, y, z0)) for (x, y) in pts]
    vT = [bm.verts.new((x, y, z1)) for (x, y) in pts]
    bm.faces.new(list(reversed(vB)))
    bm.faces.new(vT)
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        bm.faces.new([vB[i], vB[j], vT[j], vT[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def bm_slope_groove_strip(x0, x1, y0, y1, depth=GROOVE_D):
    tilt_rad = math.radians(TILT_DEG)
    xc = (x0 + x1) / 2.0
    yc = (y0 + y1) / 2.0
    zc = z_top(yc) - depth / 2.0 + 2.0
    len_y = (y1 - y0) / COS_TILT
    return bm_oriented_box((xc, yc, zc), (x1 - x0, len_y, depth + 4.0), (tilt_rad, 0, 0))


def bm_slope_u_groove(x0, x1, y0, y1, open_side, col, width=GROOVE_W, depth=GROOVE_D):
    outer = create_mesh_obj("_tmp_u_out", bm_slope_groove_strip(x0, x1, y0, y1, depth), col)
    ix0 = (x0 + width) if open_side == 'R' else (x0 - 2.0)
    ix1 = (x1 + 2.0) if open_side == 'R' else (x1 - width)
    apply_bool(outer, bm_slope_groove_strip(ix0, ix1, y0 + width, y1 - width, depth + 4.0), 'DIFFERENCE', col)
    bm = bmesh.new(); bm.from_mesh(outer.data)
    me = outer.data
    bpy.data.objects.remove(outer, do_unlink=True); bpy.data.meshes.remove(me, do_unlink=True)
    return bm


def apply_bool(target_obj, cutter_bm, operation='DIFFERENCE', tmp_col=None):
    if tmp_col is None:
        tmp_col = bpy.context.scene.collection
    cutter = create_mesh_obj("_tmp_cutter", cutter_bm, tmp_col)
    mod = target_obj.modifiers.new(name="Bool", type='BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = target_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mesh_data = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(mesh_data, do_unlink=True)


def apply_bool_list(target_obj, cutter_bms, operation='DIFFERENCE', tmp_col=None):
    for bm in cutter_bms:
        apply_bool(target_obj, bm, operation=operation, tmp_col=tmp_col)


def merge_bms(bm_list):
    out = bmesh.new()
    for b in bm_list:
        me = bpy.data.meshes.new("_m")
        b.to_mesh(me)
        b.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me, do_unlink=True)
    return out


def bevel_selected_outer_edges(obj, edge_filter_fn, width=2.5, segments=4, profile=0.5):
    """仅对最外侧非对接棱做 Braun 倒角/圆角 (显式 profile=0.5 杜绝 Blender 默认 0.0 凹台阶!), 严禁触碰任何拼接面与水平分型面!"""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    target_edges = [e for e in bm.edges if edge_filter_fn(e)]
    if target_edges:
        bmesh.ops.bevel(bm, geom=target_edges, offset=width, segments=segments, profile=profile, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


# ==============================================================================
# 1A + 1C. 核心底置风扇增压腔 (V5.20 双分体零台阶版: 01A1 无底板贯通前舱 + 01C 纯平前盖板!)
#     - 01A1_Core_Fan_Housing (248.0 x 244.0 x 61.8 mm):
#       * 前舱 (X=94..326, Y=64..131) 彻底去掉底板并消除 3 个旧底面口袋, 12mm 实心前壁从顶部敞口直拧 07!
#       * 中央 4.0mm 通高承重主筋 + 前后 45° 连续自支撑托檐 + 4 颗 Z=35 贴床落地零悬垂角柱 (37.8° 免支撑沉头座)!
#       * 6 颗底面 CORE_M3_PTS 100% 原位保留 (对 02 零改动), 100% 零支撑、0 非流形、单壳连通!
#     - 01C_Core_Front_Lid (231.6 x 66.6 x 6.5 mm):
#       * 导出 STL 自动 Rx(-9.5°) 纯平贴床 Z=0 打印 (0 支撑、0 台阶纹), 与两侧 04A2/05A2 质感 100% 统一!
#       * 底面 4 颗 Ø4.1×4.8mm 盲孔预压 M3×4 黄铜热熔螺母 (上方留 1.7mm 实心顶面), 底部 4× M3×10 螺丝隐形锁紧!
#       * 后缘 Y=131.0 接缝完全压在 Y=116.0..131.4 记忆海绵槽正下方, 气密零漏风!
# ==============================================================================
def build_core_upper_plenum(col, mats):
    tilt_rad = math.radians(TILT_DEG)
    n_top = Vector((0.0, -math.sin(tilt_rad), math.cos(tilt_rad)))
    lid_rot = (tilt_rad, 0.0, 0.0)

    bm = bm_wedge_y(X1, X2, Y_FRONT, Y_TOTAL, Z_SPLIT, z_top(Y_FRONT), z_top(Y_TOTAL))
    obj = create_mesh_obj("01A1_Core_Fan_Housing", bm, col, mats["braun_shell"])

    cuts = []
    # 1) 顶部完全敞开的风扇+稳压腔 (内宽 243.0mm X:88.5..331.5, 内深 122.0mm Y:144.0..266.0)
    cuts.append(bm_box(
        X1 + WALL, X2 - WALL,
        FAN_Y_CENTER - 61.0, FAN_Y_CENTER + 61.0,
        FAN_Z_BOT, 120.0
    ))
    # 1b) 前半段无底板上下贯通轻量化前舱 (X=94..326, Y=64..131, 彻底消除大块 9.5° 斜坡台阶与旧底面口袋!)
    cuts.append(bm_box(CORE_LID_X0, CORE_LID_X1, CORE_LID_Y0, CORE_LID_Y1, Z_SPLIT - 2.0, 120.0))

    # 2) 5.0mm 水平底置风扇托板上的 双 Ø116mm 圆形进风口 + 8颗45°自支撑三模沉头固定孔!
    fan_hole_profile = [
        (4.5, Z_SPLIT - 1.0),
        (4.5, Z_SPLIT + 2.2),
        (2.3, Z_SPLIT + 4.4),
        (2.3, FAN_Z_BOT + 1.0),
    ]
    for fx in (FAN1_X, FAN2_X):
        cuts.append(bm_cylinder((fx, FAN_Y_CENTER, Z_SPLIT + FAN_PLATE_T / 2.0), 58.0, FAN_PLATE_T + 4.0, segments=64))
        for dx in (-FAN_HOLE_PITCH/2, FAN_HOLE_PITCH/2):
            for dy in (-FAN_HOLE_PITCH/2, FAN_HOLE_PITCH/2):
                cuts.append(bm_revolved_hole(fx + dx, FAN_Y_CENTER + dy, fan_hole_profile, segments=24))

    # 3) 顶面 01B Braun 格栅板定位阶梯沉台
    cuts.append(bm_slope_groove_strip(GRILLE_X0 - 0.35, GRILLE_X1 + 0.35, GRILLE_Y0 - 0.35, GRILLE_Y1 + 0.35, depth=GRILLE_THICK + 0.25))

    # 4) 左右侧壁顶面扩压导流豁口
    cuts.append(bm_slope_groove_strip(X1 - 1.0, X1 + WALL + 1.0, SPREAD_Y0, SPREAD_Y1, depth=10.5))
    cuts.append(bm_slope_groove_strip(X2 - WALL - 1.0, X2 + 1.0, SPREAD_Y0, SPREAD_Y1, depth=10.5))

    # 5) 跨三段超宽海绵密封槽 — 核心中段前后横槽 (前槽在 01A1 两侧 8mm 边墙与 01C 顶面无缝衔接!)
    cuts.append(bm_slope_groove_strip(X1 - 1.0, X2 + 1.0, SEAL_Y0, SEAL_Y0 + GROOVE_W, GROOVE_D))
    cuts.append(bm_slope_groove_strip(X1 - 1.0, X2 + 1.0, SEAL_Y1 - GROOVE_W, SEAL_Y1, GROOVE_D))

    # 6) 格栅沉台前后实心承托台上 4 颗 M2 热熔螺母孔
    grille_screw_xs = (96.5, 323.5)
    grille_screw_ys = (140.0, 270.0)
    for gx in grille_screw_xs:
        for gy in grille_screw_ys:
            gz = z_top(gy) - GRILLE_THICK - 3.2
            cuts.append(bm_cylinder((gx, gy, gz), 1.45, 7.5, segments=16, rot_euler=(tilt_rad, 0, 0)))

    # 7) 右侧壁高位过线口 (18.0 × 8.5 mm)
    cuts.append(bm_box(X2 - 8.0, X2 + 2.0, CABLE_Y0, CABLE_Y1, CABLE_Z0, CABLE_Z1))

    # 8) 落地式免支撑燕尾槽 (Y=104 & Y=286)
    for dy in DOVETAIL_YS:
        cuts.append(bm_dovetail_y(X1, dy, Z_SPLIT - 0.5, z_top(dy) - 9.0, direction=1, clearance=0.20))
        cuts.append(bm_dovetail_y(X2, dy, Z_SPLIT - 0.5, z_top(dy) - 9.0, direction=-1, clearance=0.20))

    # 9) 12mm 实心前壁: 3 颗 07 锁紧 M3 通孔 + 后侧 Ø7.4mm 沉头孔 (未装 01C 前从顶部敞口直拧, 彻底取消旧底面口袋!)
    for mx in (X1 + 30.0, X_CENTER, X2 - 30.0):
        cuts.append(bm_cylinder((mx, Y_FRONT + 3.0, Z_SPLIT + 8.5), 1.75, 14.0, segments=20, rot_euler=(math.pi/2, 0, 0)))
        cuts.append(bm_cylinder((mx, Y_FRONT + 9.5, Z_SPLIT + 8.5), 3.70, 7.0, segments=24, rot_euler=(math.pi/2, 0, 0)))

    apply_bool_list(obj, cuts, 'DIFFERENCE', col)

    # 融合前舱承重与紧固骨架 (全部单壳连通、100% 零悬垂零支撑!):
    #   (a) 中段 2 颗 CORE_M3_PTS 贴床连墙实心底螺母座 (92.5, 117.5) & (327.5, 117.5)
    #   (b) 位置 B 左右对称双 3.2mm 黄金比例承重纵筋 (X=163.0 / 257.0, 210±47mm, 精准平分3颗07螺丝中点、完全避让X=210中螺丝!)
    #   (c) 前后连续 45° 自支撑托檐 (Y=64..68 & Y=126..131, 严密托住 01C 前后边缘!)
    #   (d) 4 颗 Z=35 贴床落地全半圆 D 型螺丝柱 (R=6.3mm, 完全包覆 9.5° 斜向沉孔零露头!)
    bosses = [
        bm_cylinder((X1 + 6.5, 117.5, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(X1 + 2.0, X1 + 8.5, 113.0, 122.0, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((X2 - 6.5, 117.5, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(X2 - 8.5, X2 - 2.0, 113.0, 122.0, Z_SPLIT, Z_SPLIT + 10.0),
        bm_wedge_y(X_CENTER - 47.0 - 1.6, X_CENTER - 47.0 + 1.6, CORE_LID_Y0 - 1.5, CORE_LID_Y1 + 1.5, Z_SPLIT,
                   z_top(CORE_LID_Y0) - CORE_LID_T - 0.05, z_top(CORE_LID_Y1) - CORE_LID_T - 0.05),
        bm_wedge_y(X_CENTER + 47.0 - 1.6, X_CENTER + 47.0 + 1.6, CORE_LID_Y0 - 1.5, CORE_LID_Y1 + 1.5, Z_SPLIT,
                   z_top(CORE_LID_Y0) - CORE_LID_T - 0.05, z_top(CORE_LID_Y1) - CORE_LID_T - 0.05),
    ]

    # 前连续 45° 托檐 (Y=64..68)
    zf0 = z_top(CORE_LID_Y0) - CORE_LID_T - 0.05
    zf1 = z_top(CORE_LID_Y0 + 4.0) - CORE_LID_T - 0.05
    bm_fl = bmesh.new()
    pf_yz = [(CORE_LID_Y0 - 2.0, zf0 - 6.0), (CORE_LID_Y0, zf0 - 6.0),
             (CORE_LID_Y0 + 4.0, zf1 - 2.0), (CORE_LID_Y0 + 4.0, zf1), (CORE_LID_Y0 - 2.0, zf0)]
    vL = [bm_fl.verts.new((CORE_LID_X0 - 2.0, y, z)) for (y, z) in pf_yz]
    vR = [bm_fl.verts.new((CORE_LID_X1 + 2.0, y, z)) for (y, z) in pf_yz]
    bm_fl.faces.new(list(reversed(vL))); bm_fl.faces.new(vR)
    for i in range(len(pf_yz)):
        j = (i + 1) % len(pf_yz)
        bm_fl.faces.new([vL[i], vL[j], vR[j], vR[i]])
    bmesh.ops.recalc_face_normals(bm_fl, faces=bm_fl.faces)
    bosses.append(bm_fl)

    # 后连续 45° 托檐 (Y=126..131, 位于海绵槽正下方稳固承托 01C 后缘!)
    zr0 = z_top(CORE_LID_Y1 - 5.0) - CORE_LID_T - 0.05
    zr1 = z_top(CORE_LID_Y1) - CORE_LID_T - 0.05
    bm_rl = bmesh.new()
    pr_yz = [(CORE_LID_Y1 + 2.0, zr1 - 7.5), (CORE_LID_Y1 + 2.0, zr1),
             (CORE_LID_Y1 - 5.0, zr0), (CORE_LID_Y1 - 5.0, zr0 - 2.5), (CORE_LID_Y1, zr1 - 7.5)]
    vL2 = [bm_rl.verts.new((CORE_LID_X0 - 2.0, y, z)) for (y, z) in pr_yz]
    vR2 = [bm_rl.verts.new((CORE_LID_X1 + 2.0, y, z)) for (y, z) in pr_yz]
    bm_rl.faces.new(list(reversed(vL2))); bm_rl.faces.new(vR2)
    for i in range(len(pr_yz)):
        j = (i + 1) % len(pr_yz)
        bm_rl.faces.new([vL2[i], vL2[j], vR2[j], vR2[i]])
    bmesh.ops.recalc_face_normals(bm_rl, faces=bm_rl.faces)
    bosses.append(bm_rl)

    # 4 颗 Z=35 贴床落地全半圆 D 型螺丝柱 (R=6.3mm, 与后方两颗半圆底柱及左右翼 04A1/05A1 螺柱 100% 同款造型语言, 零悬垂!)
    for (tx, ty) in CORE_LID_M3_PTS:
        is_left = (tx < X_CENTER)
        x_wall = CORE_LID_X0 if is_left else CORE_LID_X1
        yc = 75.2 if ty < 90.0 else 103.8
        r_d = 6.3
        x_embed = (x_wall - 2.0) if is_left else (x_wall + 2.0)
        segs = 20
        pts = []
        if is_left:
            pts.append((x_embed, yc - r_d))
            for i in range(segs + 1):
                a = -math.pi / 2.0 + math.pi * i / segs
                pts.append((tx + r_d * math.cos(a), yc + r_d * math.sin(a)))
            pts.append((x_embed, yc + r_d))
        else:
            pts.append((x_embed, yc + r_d))
            for i in range(segs + 1):
                a = math.pi / 2.0 + math.pi * i / segs
                pts.append((tx + r_d * math.cos(a), yc + r_d * math.sin(a)))
            pts.append((x_embed, yc - r_d))
        bm_dp = bmesh.new()
        v_bot = [bm_dp.verts.new((x, y, Z_SPLIT)) for (x, y) in pts]
        v_top = [bm_dp.verts.new((x, y, z_top(y) - CORE_LID_T - 0.05)) for (x, y) in pts]
        bm_dp.faces.new(list(reversed(v_bot)))
        bm_dp.faces.new(v_top)
        n_p = len(pts)
        for i in range(n_p):
            j = (i + 1) % n_p
            bm_dp.faces.new([v_bot[i], v_bot[j], v_top[j], v_top[i]])
        bmesh.ops.recalc_face_normals(bm_dp, faces=bm_dp.faces)
        bosses.append(bm_dp)
    apply_bool_list(obj, bosses, 'UNION', col)

    # 钻 6 颗底面 CORE_M3_PTS 热熔螺母盲孔 + 4 颗 37.8° 免支撑锥台 M3×10 沉头孔!
    holes = [bm_cylinder((mx, my, Z_SPLIT + 3.2), 2.05, 8.5, segments=24) for (mx, my) in CORE_M3_PTS]
    for (tx, ty) in CORE_LID_M3_PTS:
        p_seat = Vector((tx, ty, z_top(ty) - CORE_LID_T - 0.05))
        bm_cb = bm_revolved_hole(0.0, 0.0, [(3.3, -24.0), (3.3, -6.6), (1.75, -4.6), (1.75, 2.5)], segments=24)
        bmesh.ops.transform(bm_cb, matrix=Matrix.Translation(p_seat) @ Euler(lid_rot, 'XYZ').to_matrix().to_4x4(), verts=bm_cb.verts)
        holes.append(bm_cb)
    apply_bool_list(obj, holes, 'DIFFERENCE', col)

    # ==========================================================================
    # 1C. 核心区纯平内嵌前盖板 (01C_Core_Front_Lid: 231.6 × 66.6 × 6.5 mm)
    #     - 导出自动 Rx(-9.5°) 纯平贴床 Z=0 打印 -> 100% 零支撑、彻底消除前甲板 9.5° 台阶纹!
    #     - 底面预埋 4 颗 M3×4 黄铜热熔螺母 (盲孔深 4.8mm, 顶留 1.7mm 光洁实心面), 底部 4× M3×10 锁紧!
    # ==========================================================================
    lx0, lx1 = CORE_LID_X0 + CORE_LID_CLR, CORE_LID_X1 - CORE_LID_CLR
    ly0, ly1 = CORE_LID_Y0 + CORE_LID_CLR, CORE_LID_Y1 - CORE_LID_CLR
    bm_l = bmesh.new()
    vs_c = [
        bm_l.verts.new((lx0, ly0, z_top(ly0) - CORE_LID_T)), bm_l.verts.new((lx1, ly0, z_top(ly0) - CORE_LID_T)),
        bm_l.verts.new((lx1, ly1, z_top(ly1) - CORE_LID_T)), bm_l.verts.new((lx0, ly1, z_top(ly1) - CORE_LID_T)),
        bm_l.verts.new((lx0, ly0, z_top(ly0))),              bm_l.verts.new((lx1, ly0, z_top(ly0))),
        bm_l.verts.new((lx1, ly1, z_top(ly1))),              bm_l.verts.new((lx0, ly1, z_top(ly1))),
    ]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
        bm_l.faces.new([vs_c[i] for i in f])
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    core_lid = create_mesh_obj("01C_Core_Front_Lid", bm_l, col, mats["braun_shell"])

    core_lid_cuts = [bm_slope_groove_strip(X1 - 1.0, X2 + 1.0, SEAL_Y0, SEAL_Y0 + GROOVE_W, GROOVE_D)]
    for (tx, ty) in CORE_LID_M3_PTS:
        p_in = Vector((tx, ty, z_top(ty) - CORE_LID_T)) + n_top * 2.15
        core_lid_cuts.append(bm_cylinder(p_in, 2.05, 5.3, segments=24, rot_euler=lid_rot))
    apply_bool_list(core_lid, core_lid_cuts, 'DIFFERENCE', col)

    # ==========================================================================
    # 1B. 独立可拆 Braun 理性秩序平行格栅顶盖 (01B_Top_Braun_Grille)
    #     - 242.4 × 139.9 × 3.5 mm 闭合边框+10列×2段平行格栅, 导出STL自动放平 Z=0 100%免支撑!
    #     - 装配态与海绵框/双扇 100% 同心于 (210.0, 205.0), 四角4颗M2沉头螺丝稳锁于01A1实心前后台阶!
    # ==========================================================================
    g_w = GRILLE_X1 - GRILLE_X0                 # 242.4 mm
    g_len = (GRILLE_Y1 - GRILLE_Y0) / COS_TILT  # 139.92 mm
    bm_g = bm_box(-g_w / 2.0, g_w / 2.0, -g_len / 2.0, g_len / 2.0, -GRILLE_THICK / 2.0, GRILLE_THICK / 2.0)
    grille = create_mesh_obj("01B_Top_Braun_Grille", bm_g, col, mats["ice_blue_petg"])

    g_cuts = []
    # 闭合外框留 左右各11.2mm / 前后各9.8mm 实心边框 (精准框出 120mm 双扇开口, 下面不露台阶!)
    bar_w = 3.2
    slot_w = 19.0
    # 2*(5*19.0 + 4*3.2) + 4.4 = 220.0mm -> 左右边框各 (242.4 - 220.0)/2 = 11.2mm
    half_len = (g_len - 19.6 - 3.2) / 2.0
    for i in range(5):
        rx0 = 2.2 + i * (slot_w + bar_w)
        lx0 = -rx0 - slot_w
        for sy0, sy1 in ((-half_len - 1.6, -1.6), (1.6, half_len + 1.6)):
            g_cuts.append(bm_box(rx0, rx0 + slot_w, sy0, sy1, -GRILLE_THICK, GRILLE_THICK))
            g_cuts.append(bm_box(lx0, lx0 + slot_w, sy0, sy1, -GRILLE_THICK, GRILLE_THICK))
    # 四角 4 颗 M2 沉头固定孔 (精准对齐 01A1 Y=140.2 & 269.8 实心承托台螺孔!)
    yc_g = (GRILLE_Y0 + GRILLE_Y1) / 2.0
    for gx_world in grille_screw_xs:
        for gy_world in grille_screw_ys:
            lx = gx_world - X_CENTER
            ly = (gy_world - yc_g) / COS_TILT
            g_cuts.append(bm_cylinder((lx, ly, 0.0), 1.2, GRILLE_THICK + 4.0, segments=16))
            g_cuts.append(bm_cylinder((lx, ly, GRILLE_THICK / 2.0 - 0.5), 2.3, 2.0, segments=16))
    apply_bool_list(grille, g_cuts, 'DIFFERENCE', col)

    # 通过 Object Transform 严格沿 9.5° 顶面法向精准落位至 01A1 顶部沉台 (0.00 mm³ 绝对零干涉!)
    n_slope = Vector((0.0, -math.sin(tilt_rad), math.cos(tilt_rad)))
    p_top_mid = Vector((X_CENTER, yc_g, z_top(yc_g)))
    grille.location = p_top_mid - n_slope * (GRILLE_THICK / 2.0 + 0.08)
    grille.rotation_euler = (tilt_rad, 0.0, 0.0)

    return obj, grille, core_lid


# ==============================================================================
# 2. 核心下消音进风底座 (02_Core_Lower_Intake_Base: 248.0 x 244.0 x 29.0 mm, V5.3 100% 彻底零支撑重构!)
#    - 彻底删除顶部 0.2mm 头发丝细梁 (抽屉槽在 Z=35 顶面完全敞开, 由 01A 平整底面封顶!)
#    - 彻底删除 90° 悬空薄片导轨 -> 升级为「落地实心阶梯导轨墙」(下段厚19.5mm至X=105.5/314.5, 上段缩回99.5/320.5)
#      * 03 抽屉左右实打实搭在 5.5mm 宽实心平台上, 两侧 0.5mm 导向壁精准限位, 绝不掉落也不悬垂!
#      * 6 颗 M3 紧固孔全部内嵌在 13.5mm 厚实心侧墙内, 取消孤立细立柱, 抗拧强度暴涨!
#    - 前壁下进风口升级为 4 道 Braun 跑道形进风窗 (3根8mm落地竖筋把221mm长桥切成4段34mm短桥, 0支撑!)
# ==============================================================================
def build_core_lower_base(col, mats):
    bm = bm_box(X1, X2, Y_FRONT, Y_TOTAL, Z_BASE_BOT, Z_SPLIT)
    obj = create_mesh_obj("02_Core_Lower_Intake_Base", bm, col, mats["ice_blue_petg"])

    cuts = []
    # 1) 下层主进风静压腔 (Z=9.0..25.5, V5.18: 后壁收至 Y=281.0 与后止位墙齐平实心落地, 彻底消除 209×9mm 后壁 90° 悬空挑檐!)
    cuts.append(bm_box(105.5, 314.5, Y_FRONT + 6.0, 281.0, Z_BASE_BOT + BOT_THICK, 25.5))
    # 2) 上层防尘抽屉滑槽 (Z=25.3..37.0 顶部完全敞开无头发丝细梁! 宽221mm留0.5mm顺滑导向间隙, 后止位Y=281.0!)
    cuts.append(bm_box(DRAWER_X0 - 0.5, DRAWER_X1 + 0.5, Y_FRONT - 2.0, 281.0, 25.3, Z_SPLIT + 2.0))
    # 3) 前壁 4 段对称 Braun 跑道形主进风窗 (3根8mm落地竖筋支撑, 单窗平桥仅34mm, 100%零支撑!)
    for fvx in FRONT_VENT_XS:
        cuts.append(bm_stadium_y(fvx, Y_FRONT - 2.0, Y_FRONT + 10.0, VENT_Z_CENTER, FRONT_VENT_H, FRONT_VENT_W))
    # 4) 左右侧 4 道 Braun 跑道形进风窗 (直接贯穿 19.5mm 落地阶梯导轨墙直通中心进风腔, 100%零旁路低于滤网!)
    for sy_c in (92.0, 142.0, 192.0, 242.0):
        cuts.append(bm_stadium_x(X1 - 2.0, 107.5, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
        cuts.append(bm_stadium_x(312.5, X2 + 2.0, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
    # 5) 底面双组静音辅助进风槽 (严格对称, 距导轨墙内缘 6.5mm 实体筋; V5.4 已彻底填实底部RGB槽, 底面100%平整贴床!)
    for bx0, bx1 in [(112.0, 204.0), (216.0, 308.0)]:
        for by0, by1 in [(90.0, 144.0), (160.0, 214.0), (228.0, 268.0)]:
            cuts.append(bm_box(bx0, bx1, by0, by1, Z_BASE_BOT - 2.0, Z_BASE_BOT + BOT_THICK + 2.0))
    # 6) 后止位实心墙 (Y=281..296) 内置 2 颗 Ø6×2mm 磁吸定位槽 (与 03 抽屉背面磁铁精准吸合!)
    for mx in (DRAWER_X0 + 11.0, DRAWER_X1 - 11.0):
        cuts.append(bm_cylinder((mx, 281.8, 30.0), 3.125, 2.6, segments=24, rot_euler=(math.pi/2, 0, 0)))
    # 8) 6 颗内嵌实心侧墙的 45° 自支撑深沉头 M3 过孔 (统一适配标准 M3×16 螺丝, 0支撑 0穿抽屉 0穿灯槽!)
    m3_hole_profile = [
        (3.3, Z_BASE_BOT - 1.0),
        (3.3, 23.0),
        (1.75, 24.55),
        (1.75, Z_SPLIT + 1.0),
    ]
    for (mx, my) in CORE_M3_PTS:
        cuts.append(bm_revolved_hole(mx, my, m3_hole_profile, segments=20))

    apply_bool_list(obj, cuts, 'DIFFERENCE', col)
    return obj


# ==============================================================================
# 3. 零旁路磁吸抽拉防尘滤网抽屉 (03_Dust_Filter_Drawer: 220 x 242 x 9.0 mm, 居中对称!)
# ==============================================================================
def build_dust_filter_drawer(col, mats):
    bm = bm_box(DRAWER_X0, DRAWER_X1, 38.0, 280.0, 25.5, 34.5)
    obj = create_mesh_obj("03_Dust_Filter_Drawer", bm, col, mats["ice_blue_petg"])

    cuts = []
    win_xs = [(DRAWER_X0 + 7.0, DRAWER_X0 + 71.0), (DRAWER_X0 + 76.0, DRAWER_X0 + 144.0), (DRAWER_X0 + 149.0, DRAWER_X1 - 7.0)]
    win_ys = [(68.0, 134.0), (139.0, 205.0), (210.0, 272.0)]
    for (wx0, wx1) in win_xs:
        for (wy0, wy1) in win_ys:
            cuts.append(bm_box(wx0, wx1, wy0, wy1, 23.0, 37.0))
    cuts.append(bm_box(DRAWER_X0 + 4.0, DRAWER_X1 - 4.0, 64.0, 276.0, 31.0, 37.0))
    cuts.append(bm_box(X_CENTER - 40.0, X_CENTER + 40.0, 37.0, 50.0, 25.0, 30.0))
    # 背面 2 颗 Ø6×2mm 磁铁槽 (与 02 后止位墙 Y=281 磁铁推到底自动吸合锁紧!)
    for mx in (DRAWER_X0 + 11.0, DRAWER_X1 - 11.0):
        cuts.append(bm_cylinder((mx, 279.2, 30.0), 3.125, 2.6, segments=24, rot_euler=(math.pi/2, 0, 0)))

    apply_bool_list(obj, cuts, 'DIFFERENCE', col)
    return obj


# ==============================================================================
# 4. 左主托翼 (V5.19 与右翼 05A1+05A2 100% 绝对镜像双分体: 04A1 空心外框 + 04A2 纯平内嵌顶盖 + 04B 冰蓝掏空底盖!)
#    - 100% 零支撑、彻底消除左翼顶面 9.5° 阶梯纹、左右翼接缝与表面纹路绝对对称!
#    - 100% 兼容现有 04B (5颗贴床连墙M3柱对齐 LEFT_WING_M3_PTS) 与 06 (前壁2孔保持 Z=42.5mm 且可从敞开顶面直拧)!
# ==============================================================================
def build_left_wing(col, mats):
    LID_T = 13.5                 # 与右翼 05A2 完全一致 (10.5mm 扩压槽底留 3.0mm 气密实心壁)
    LID_Y0 = Y_FRONT + 12.0      # 64.0 (12.0mm 实心前壁, 稳固容纳 06 M3 沉孔与 (78,62) 底 M3 柱)
    LID_Y1 = Y_TOTAL - 6.0       # 290.0
    LID_X0 = X0 + 6.0            # 6.0  (精确镜像右翼 414.0 -> 420-414 = 6.0)
    LID_X1 = X1 - 6.0            # 80.0 (精确镜像右翼 340.0 -> 420-340 = 80.0)
    LID_CLR = 0.20               # 顶盖四周 0.20mm 舒适落入公差
    LID_M3_PTS = [(11.0, 104.0), (75.0, 104.0), (11.0, 282.0), (75.0, 282.0)]
    tilt_rad = math.radians(TILT_DEG)
    n_top = Vector((0.0, -math.sin(tilt_rad), math.cos(tilt_rad)))
    lid_rot = (tilt_rad, 0.0, 0.0)

    # --- 04A1 左翼空心外框主体 (90.5 × 244.0 × 61.8 mm, 底面 Z=35 贴床 100% 零支撑!) ---
    bm_up = bm_wedge_y(X0, X1, Y_FRONT, Y_TOTAL, Z_SPLIT, z_top(Y_FRONT), z_top(Y_TOTAL))
    up_frame = create_mesh_obj("04A1_Left_Wing_Frame", bm_up, col, mats["braun_shell"])

    # V5.8 Braun 外棱精修 (单次统一 3.2mm 45° 建筑感倒角: 后竖棱 + 顶部外棱同步切出完美斜接角, 与 06/04B 0.00mm无缝贯通!)
    bevel_selected_outer_edges(
        up_frame,
        lambda e: all(abs(v.co.x - X0) < 0.01 for v in e.verts) and (
            all(abs(v.co.y - Y_TOTAL) < 0.01 for v in e.verts) or all(v.co.z > 46.0 for v in e.verts)
        ),
        width=3.2, segments=1, profile=0.5
    )

    adds_f = [bm_dovetail_y(X1, dy, Z_SPLIT, z_top(dy) - 9.5, direction=1, clearance=0.0) for dy in DOVETAIL_YS]
    apply_bool_list(up_frame, adds_f, 'UNION', col)

    cuts_f = [
        # 中央 74×226mm 上下全贯通敞开窗口 -> 100% 免支撑 + 附带左翼隐藏储物舱!
        bm_box(LID_X0, LID_X1, LID_Y0, LID_Y1, Z_SPLIT - 2.0, 120.0),
        # 右侧 6mm 边框顶面延续 U 型海绵槽与 10.5mm 扩压槽 (与 04A2 顶盖及 01A 0.00mm 无缝对接!)
        bm_slope_u_groove(SEAL_X0, X1 + 1.0, SEAL_Y0, SEAL_Y1, 'R', col),
        bm_slope_groove_strip(SPREAD_L0, SPREAD_L1 + 1.0, SPREAD_Y0, SPREAD_Y1, depth=10.5),
    ]
    # 12mm 实心前壁: 2 颗 06 锁紧 M3 通孔与后侧 Ø7.4mm 沉头孔 (保持 Z=42.5mm 100% 兼容现有 06, 距 (78,62) M3 柱净空 5.8mm!)
    for mx in (X0 + 22.0, X1 - 22.0):
        cuts_f.append(bm_cylinder((mx, Y_FRONT + 3.0, Z_SPLIT + 7.5), 1.75, 14.0, segments=20, rot_euler=(math.pi/2, 0, 0)))
        cuts_f.append(bm_cylinder((mx, Y_FRONT + 9.5, Z_SPLIT + 7.5), 3.70, 7.0, segments=24, rot_euler=(math.pi/2, 0, 0)))
    apply_bool_list(up_frame, cuts_f, 'DIFFERENCE', col)

    # 融合: (1) 5 颗贴床连墙实心 M3 底螺母座 (100% 连通 0 悬空 0 支撑, 严密对齐现有 04B!) + (2) 4 处 45° 自支撑内嵌顶盖托台!
    boss_f = [
        bm_cylinder((78.0, 62.0, Z_SPLIT + 4.25), 4.5, 8.5, segments=24),
        bm_cylinder((23.0, 117.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(3.0, 23.0, 112.5, 121.5, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((74.0, 117.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(74.0, 83.0, 112.5, 121.5, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((23.0, 271.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(3.0, 23.0, 266.5, 275.5, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((74.0, 271.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(74.0, 83.0, 266.5, 275.5, Z_SPLIT, Z_SPLIT + 10.0),
    ]
    for (tx, ty) in LID_M3_PTS:
        is_left = (tx < 43.0)
        y0_t, y1_t = ty - 6.0, ty + 6.0
        zs0 = z_top(y0_t) - LID_T - 0.05
        zs1 = z_top(y1_t) - LID_T - 0.05
        zb0 = max(Z_SPLIT, zs0 - 14.0)
        zb1 = max(Z_SPLIT, zs1 - 14.0)
        bm_tab = bmesh.new()
        if is_left:
            prof0 = [(3.0, zb0), (6.0, zb0), (16.0, zs0 - 4.0), (16.0, zs0), (3.0, zs0)]
            prof1 = [(3.0, zb1), (6.0, zb1), (16.0, zs1 - 4.0), (16.0, zs1), (3.0, zs1)]
        else:
            prof0 = [(83.0, zb0), (83.0, zs0), (70.0, zs0), (70.0, zs0 - 4.0), (80.0, zb0)]
            prof1 = [(83.0, zb1), (83.0, zs1), (70.0, zs1), (70.0, zs1 - 4.0), (80.0, zb1)]
        vf = [bm_tab.verts.new((x, y0_t, z)) for (x, z) in prof0]
        vb = [bm_tab.verts.new((x, y1_t, z)) for (x, z) in prof1]
        bm_tab.faces.new(list(reversed(vf)))
        bm_tab.faces.new(vb)
        for i in range(len(prof0)):
            j = (i + 1) % len(prof0)
            bm_tab.faces.new([vf[i], vf[j], vb[j], vb[i]])
        bmesh.ops.recalc_face_normals(bm_tab, faces=bm_tab.faces)
        boss_f.append(bm_tab)
    apply_bool_list(up_frame, boss_f, 'UNION', col)

    # 钻 5 颗底面 M3×4 热熔螺母盲孔 + 4 颗顶盖托台 37.8° 陡锥自支撑 M3×10 沉头孔!
    holes_f = [bm_cylinder((mx, my, Z_SPLIT + 2.5), 2.05, 8.0, segments=20) for mx, my in LEFT_WING_M3_PTS]
    for (tx, ty) in LID_M3_PTS:
        p_seat = Vector((tx, ty, z_top(ty) - LID_T - 0.05))
        bm_cb = bm_revolved_hole(0.0, 0.0, [
            (3.3, -15.0),
            (3.3, -6.00),
            (1.75, -4.00),
            (1.75,  2.50),
        ], segments=24)
        bmesh.ops.transform(bm_cb, matrix=Matrix.Translation(p_seat) @ Euler(lid_rot, 'XYZ').to_matrix().to_4x4(), verts=bm_cb.verts)
        holes_f.append(bm_cb)
    apply_bool_list(up_frame, holes_f, 'DIFFERENCE', col)

    # --- 04A2 左翼纯平内嵌顶盖 (73.6 × 225.6 × 13.5 mm, 底面 100% 纯平, 导出自动放平 Z=0 100% 零支撑!) ---
    lx0, lx1 = LID_X0 + LID_CLR, LID_X1 - LID_CLR
    ly0, ly1 = LID_Y0 + LID_CLR, LID_Y1 - LID_CLR
    bm_lid = bmesh.new()
    vs_l = [
        bm_lid.verts.new((lx0, ly0, z_top(ly0) - LID_T)), bm_lid.verts.new((lx1, ly0, z_top(ly0) - LID_T)),
        bm_lid.verts.new((lx1, ly1, z_top(ly1) - LID_T)), bm_lid.verts.new((lx0, ly1, z_top(ly1) - LID_T)),
        bm_lid.verts.new((lx0, ly0, z_top(ly0))),         bm_lid.verts.new((lx1, ly0, z_top(ly0))),
        bm_lid.verts.new((lx1, ly1, z_top(ly1))),         bm_lid.verts.new((lx0, ly1, z_top(ly1))),
    ]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
        bm_lid.faces.new([vs_l[i] for i in f])
    bmesh.ops.recalc_face_normals(bm_lid, faces=bm_lid.faces)
    up_lid = create_mesh_obj("04A2_Left_Wing_Top_Lid", bm_lid, col, mats["braun_shell"])

    cuts_lid = [
        bm_slope_u_groove(SEAL_X0, X1 + 1.0, SEAL_Y0, SEAL_Y1, 'R', col),
        bm_slope_groove_strip(SPREAD_L0, SPREAD_L1 + 1.0, SPREAD_Y0, SPREAD_Y1, depth=10.5),
    ]
    for (tx, ty) in LID_M3_PTS:
        p_in = Vector((tx, ty, z_top(ty) - LID_T)) + n_top * 2.5
        cuts_lid.append(bm_cylinder(p_in, 2.05, 8.0, segments=20, rot_euler=lid_rot))
    apply_bool_list(up_lid, cuts_lid, 'DIFFERENCE', col)

    # --- 04B 左翼冰川透明浅蓝底盖 (V5.18 做法2: 5mm晶透薄壁掏空风道壳 + 5颗连墙全高M3实心螺柱 + 经典封闭半圆跑道窗C, 体积直降-67%!) ---
    WING_WALL_T = 5.0
    WING_FLOOR_Z = Z_BASE_BOT + 3.5  # 9.5mm 实心底板 (高于 1.5mm TPU 脚垫沉槽 +2.0mm!)
    bm_bot = bm_box(X0, X1, Y_FRONT, Y_TOTAL, Z_BASE_BOT, Z_SPLIT)
    bot = create_mesh_obj("04B_Left_Wing_Bottom", bm_bot, col, mats["ice_blue_petg"])
    bevel_selected_outer_edges(
        bot,
        lambda e: all(abs(v.co.x - X0) < 0.01 and abs(v.co.y - Y_TOTAL) < 0.01 for v in e.verts),
        width=3.2, segments=1, profile=0.5
    )
    # 1) 掏空内部变成敞口大风道托盘 (由 04A 平整底面在 Z=35 封顶, 告别内部 Gyroid 发雾且打印耗时直接砍半!)
    apply_bool_list(bot, [bm_box(X0 + WING_WALL_T, X1 - WING_WALL_T, Y_FRONT + WING_WALL_T, Y_TOTAL - WING_WALL_T, WING_FLOOR_Z, Z_SPLIT + 2.0)], 'DIFFERENCE', col)

    # 2) 融合 5 颗全高 Ø11mm M3 实心螺柱及贴墙加强筋 (100% 单壳连通 0 悬空, 严格避开全部 4 组侧窗!)
    boss_04b = []
    for (mx, my) in LEFT_WING_M3_PTS:
        boss_04b.append(bm_cylinder((mx, my, (Z_BASE_BOT + Z_SPLIT) / 2.0), 5.5, Z_SPLIT - Z_BASE_BOT, segments=24))
        if abs(my - 62.0) < 1.0:
            boss_04b.append(bm_box(mx - 4.0, mx + 4.0, Y_FRONT + 2.0, my, Z_BASE_BOT, Z_SPLIT))
        if abs(mx - X0) < 25.0:
            boss_04b.append(bm_box(X0 + 2.0, mx, my - 3.0, my + 3.0, Z_BASE_BOT, Z_SPLIT))
        elif abs(X1 - mx) < 25.0:
            boss_04b.append(bm_box(mx, X1 - 2.0, my - 3.0, my + 3.0, Z_BASE_BOT, Z_SPLIT))
    apply_bool_list(bot, boss_04b, 'UNION', col)

    # 3) 仅在内外 5mm 薄壁开 4 扇经典半圆跑道窗 C + TPU 脚垫沉槽 + 5 颗 45° 自支撑 M3 沉头孔
    cuts_bot = []
    for sy_c in (92.0, 142.0, 192.0, 242.0):
        cuts_bot.append(bm_stadium_x(X0 - 2.0, X0 + WING_WALL_T + 2.0, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
        cuts_bot.append(bm_stadium_x(X1 - WING_WALL_T - 2.0, X1 + 2.0, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
    for fy in (74.0, 264.0):
        cuts_bot.append(bm_box(X0 + 31.0, X0 + 55.0, fy - 12.0, fy + 12.0, Z_BASE_BOT - 1.0, Z_BASE_BOT + 1.5))
    m3_hole_profile = [
        (3.3, Z_BASE_BOT - 1.0),
        (3.3, 23.0),
        (1.75, 24.55),
        (1.75, Z_SPLIT + 1.0),
    ]
    for mx, my in LEFT_WING_M3_PTS:
        cuts_bot.append(bm_revolved_hole(mx, my, m3_hole_profile, segments=20))
    apply_bool_list(bot, cuts_bot, 'DIFFERENCE', col)
    return up_frame, up_lid, bot


# ==============================================================================
# 5. 右主电控托翼 — V5.17 方案 A 零支撑双分体上壳 (05A1 完整外框 + 05A2 纯平内嵌顶盖) + 05B 透明浅蓝底盖
#    - 05A1_Right_Wing_Frame: 底面 Z=35 贴床 100% 零支撑! 完整保留右外侧3.2mm 45°倒角/背面/前脸(侧面0横缝与04A严格镜像!),
#      前壁加厚至 12mm 容纳 08 沉头锁紧孔, 内建 5 颗连墙实心 M3 柱 + 4 处 45° 自支撑顶盖托台(带45°自支撑M3沉头座)!
#    - 05A2_Right_Wing_Top_Lid: 均匀 13.5mm 厚纯平底面顶盖 (彻底无前槽/底面100%实心纯平!), 导出自动 Rx(-9.5°) 放平 Z=0 100% 零支撑,
#      彻底消除 9.5° 顶面阶梯纹; 从舱底向上拧 4 颗隐藏 M3×10 螺丝锁入底面预埋热熔螺母 (顶面 0 螺丝孔)!
# ==============================================================================
def build_right_elec_wing(col, mats):
    LID_T = 13.5                 # 顶盖均匀厚度 13.5mm (10.5mm 扩压槽底仍留 3.0mm 气密实心壁, 距 74.1mm 过线口余 +1.1mm!)
    LID_Y0 = Y_FRONT + 12.0      # 64.0 (前壁实心厚 12.0mm, 08 M3螺丝沉孔与前2颗底M3柱稳固埋入前壁!)
    LID_Y1 = Y_TOTAL - 6.0       # 290.0
    LID_X0 = X2 + 6.0            # 340.0
    LID_X1 = X3 - 6.0            # 414.0
    LID_CLR = 0.20               # 顶盖四周 0.20mm 舒适落入公差 (抵消 PETG 收缩免打磨!)
    LID_M3_PTS = [(345.0, 104.0), (409.0, 104.0), (345.0, 282.0), (409.0, 282.0)]
    tilt_rad = math.radians(TILT_DEG)
    n_top = Vector((0.0, -math.sin(tilt_rad), math.cos(tilt_rad)))
    lid_rot = (tilt_rad, 0.0, 0.0)

    # --- 05A1 右翼完整外框主体 (90.5 × 244.0 × 61.8 mm, 底面 Z=35 贴床 100% 零支撑!) ---
    bm_up = bm_wedge_y(X2, X3, Y_FRONT, Y_TOTAL, Z_SPLIT, z_top(Y_FRONT), z_top(Y_TOTAL))
    up_frame = create_mesh_obj("05A1_Right_Wing_Frame", bm_up, col, mats["braun_shell"])

    # V5.8 Braun 外棱精修 (与 04A 100% 镜像: 单次统一 3.2mm 45° 建筑感倒角, 侧面 0 横缝无缝贯通!)
    bevel_selected_outer_edges(
        up_frame,
        lambda e: all(abs(v.co.x - X3) < 0.01 for v in e.verts) and (
            all(abs(v.co.y - Y_TOTAL) < 0.01 for v in e.verts) or all(v.co.z > 46.0 for v in e.verts)
        ),
        width=3.2, segments=1, profile=0.5
    )

    adds_f = [bm_dovetail_y(X2, dy, Z_SPLIT, z_top(dy) - 9.5, direction=-1, clearance=0.0) for dy in DOVETAIL_YS]
    apply_bool_list(up_frame, adds_f, 'UNION', col)

    cuts_f = [
        # 中央 74×226mm 上下全贯通敞开窗口 -> 彻底免除全部电控舱内部支撑!
        bm_box(LID_X0, LID_X1, LID_Y0, LID_Y1, Z_SPLIT - 2.0, 120.0),
        # 左侧 6mm 边框顶面延续 U 型海绵槽与 10.5mm 扩压槽 (与 05A2 顶盖及 01A 0.00mm 无缝对接!)
        bm_slope_u_groove(X2 - 1.0, SEAL_X1, SEAL_Y0, SEAL_Y1, 'L', col),
        bm_slope_groove_strip(SPREAD_R0 - 1.0, SPREAD_R1, SPREAD_Y0, SPREAD_Y1, depth=10.5),
        # 左壁高位过线口 (对齐 01A 18.0×8.5mm, 完全位于 05A2 底面以下 +1.1mm!)
        bm_box(X2 - 2.0, X2 + 8.0, CABLE_Y0, CABLE_Y1, CABLE_Z0, CABLE_Z1),
        # 12mm 实心前壁: 18×8mm 前控过线直槽 + 2颗 08 锁紧 M3 通孔与后侧 Ø7.4mm 沉头孔 (敞开顶面直拧极爽!)
        bm_box(PCBA_CX - 9.0, PCBA_CX + 9.0, Y_FRONT - 2.0, LID_Y0 + 2.0, Z_SPLIT + 2.0, Z_SPLIT + 10.0),
    ]
    for mx in (X2 + 22.0, X3 - 22.0):
        cuts_f.append(bm_cylinder((mx, Y_FRONT + 3.0, Z_SPLIT + 13.0), 1.75, 14.0, segments=20, rot_euler=(math.pi/2, 0, 0)))
        cuts_f.append(bm_cylinder((mx, Y_FRONT + 9.5, Z_SPLIT + 13.0), 3.70, 7.0, segments=24, rot_euler=(math.pi/2, 0, 0)))
    apply_bool_list(up_frame, cuts_f, 'DIFFERENCE', col)

    # 融合: (1) 5 颗贴床连墙实心 M3 底螺母座 (100% 连通 0 悬空 0 支撑) + (2) 4 处 45° 自支撑内嵌顶盖托台!
    boss_f = [
        # 前2颗 (345,62) & (397,62): 直接嵌入 12mm 实心前壁, Z=35..43.5 严密低于上方 Z=48.0 08螺丝沉孔!
        bm_cylinder((345.0, 62.0, Z_SPLIT + 4.25), 4.5, 8.5, segments=24),
        bm_cylinder((397.0, 62.0, Z_SPLIT + 4.25), 4.5, 8.5, segments=24),
        # 中左 (345,167)、中右 (397,167)、后左 (345,271): 贴床 10mm 高实心连墙块 (3mm 深嵌入侧墙, 0 悬空 0 支撑, 避开主板与过线!)
        bm_cylinder((345.0, 167.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(337.0, 345.0, 162.5, 171.5, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((397.0, 167.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(397.0, 417.0, 162.5, 171.5, Z_SPLIT, Z_SPLIT + 10.0),
        bm_cylinder((345.0, 271.0, Z_SPLIT + 5.0), 4.5, 10.0, segments=24),
        bm_box(337.0, 345.0, 266.5, 275.5, Z_SPLIT, Z_SPLIT + 10.0),
    ]
    # 4 处 45° 自支撑内嵌顶盖托台 (顶面严格平行 9.5° 于 z_top(y)-13.55, 下缘精确 45.0° 零支撑!)
    for (tx, ty) in LID_M3_PTS:
        is_left = (tx < 370.0)
        y0_t, y1_t = ty - 6.0, ty + 6.0
        zs0 = z_top(y0_t) - LID_T - 0.05
        zs1 = z_top(y1_t) - LID_T - 0.05
        zb0 = max(Z_SPLIT, zs0 - 14.0)
        zb1 = max(Z_SPLIT, zs1 - 14.0)
        bm_tab = bmesh.new()
        if is_left:
            prof0 = [(337.0, zb0), (340.0, zb0), (350.0, zs0 - 4.0), (350.0, zs0), (337.0, zs0)]
            prof1 = [(337.0, zb1), (340.0, zb1), (350.0, zs1 - 4.0), (350.0, zs1), (337.0, zs1)]
        else:
            prof0 = [(417.0, zb0), (417.0, zs0), (404.0, zs0), (404.0, zs0 - 4.0), (414.0, zb0)]
            prof1 = [(417.0, zb1), (417.0, zs1), (404.0, zs1), (404.0, zs1 - 4.0), (414.0, zb1)]
        vf = [bm_tab.verts.new((x, y0_t, z)) for (x, z) in prof0]
        vb = [bm_tab.verts.new((x, y1_t, z)) for (x, z) in prof1]
        bm_tab.faces.new(list(reversed(vf)))
        bm_tab.faces.new(vb)
        for i in range(len(prof0)):
            j = (i + 1) % len(prof0)
            bm_tab.faces.new([vf[i], vf[j], vb[j], vb[i]])
        bmesh.ops.recalc_face_normals(bm_tab, faces=bm_tab.faces)
        boss_f.append(bm_tab)
    # V5.22 CH224K Type-C PD 12V 诱骗器贴床 U 型限位座 + 两侧 R=4.0mm 圆角 M2 热熔螺柱 (零悬垂零支撑!)
    boss_f.append(bm_rounded_rect_z(PCBA_CX - 8.5, PCBA_CX + 8.5, PD_Y_BACK - 2.2, 293.0, Z_SPLIT, PD_WALL_TOP, r=2.5, segs=12))
    boss_f.append(bm_rounded_rect_z(PD_M2_XS[0] - 4.0, PD_M2_XS[1] + 4.0, PD_M2_Y - 4.0, 293.0, Z_SPLIT, PD_WALL_TOP, r=4.0, segs=14))
    apply_bool_list(up_frame, boss_f, 'UNION', col)

    # 钻 5 颗底面 M3×4 热熔螺母盲孔 + 4 颗顶盖托台自支撑 M3×10 沉头孔 + CH224K 宽松 U 槽 + 单层贯通 14.0×7.5mm 跑道口 + 2×M2 孔!
    holes_f = [bm_cylinder((mx, my, Z_SPLIT + 2.5), 2.05, 8.0, segments=20) for mx, my in RIGHT_WING_M3_PTS]
    for (tx, ty) in LID_M3_PTS:
        p_seat = Vector((tx, ty, z_top(ty) - LID_T - 0.05))
        # 37.8° 陡锥自支撑阶梯沉头孔 (沿顶面法线 n_top: 计入9.5°斜角后仍严格<48°, 下部Ø6.6沉头+2.0mm锥面+上部Ø3.5光孔, 适配M3×10螺丝!)
        bm_cb = bm_revolved_hole(0.0, 0.0, [
            (3.3, -15.0),
            (3.3, -6.00),
            (1.75, -4.00),
            (1.75,  2.50),
        ], segments=24)
        bmesh.ops.transform(bm_cb, matrix=Matrix.Translation(p_seat) @ Euler(lid_rot, 'XYZ').to_matrix().to_4x4(), verts=bm_cb.verts)
        holes_f.append(bm_cb)
    # CH224K 宽松 PCB 槽 (12.0 × 24.0 mm, 底面 Z=38.5) + 中央 4.2mm 实心防推挡柱两侧 +/- 双出线通道
    holes_f.append(bm_box(PCBA_CX - PD_PCB_W / 2.0, PCBA_CX + PD_PCB_W / 2.0, PD_Y_BACK, LID_Y1 + 0.5, PD_FLOOR_Z, PD_WALL_TOP + 2.0))
    holes_f.append(bm_box(PCBA_CX - PD_PCB_W / 2.0, PCBA_CX - 2.1, PD_Y_BACK - 3.5, PD_Y_BACK + 0.5, PD_FLOOR_Z, PD_WALL_TOP + 2.0))
    holes_f.append(bm_box(PCBA_CX + 2.1, PCBA_CX + PD_PCB_W / 2.0, PD_Y_BACK - 3.5, PD_Y_BACK + 0.5, PD_FLOOR_Z, PD_WALL_TOP + 2.0))
    # 单层贯通 14.0 × 7.5 mm 博朗跑道形 Type-C 插孔 (横跨 6.0mm 实心后壁, 顶部仅 6.5mm 短桥, 100% 零支撑!)
    holes_f.append(bm_stadium_y(PCBA_CX, LID_Y1 - 0.5, Y_TOTAL + 2.0, PD_USBC_ZC, 7.5, 14.0))
    # 2 颗 M2×3 黄铜热熔螺母盲孔 (Ø3.1 × 4.6mm 深, 从敞开顶部 90° 垂直压入!)
    for mx in PD_M2_XS:
        holes_f.append(bm_cylinder((mx, PD_M2_Y, PD_WALL_TOP - 2.2), 1.55, 4.8, segments=20))
    apply_bool_list(up_frame, holes_f, 'DIFFERENCE', col)

    # --- 05C CH224K 微型 M2 锁紧压条 (29.0 × 8.0 × 3.85 mm, 导出自动 Rx(180°) 顶面贴床 Z=0, 100% 零支撑!) ---
    bm_cl = bm_rounded_rect_z(PD_M2_XS[0] - 4.0, PD_M2_XS[1] + 4.0, PD_M2_Y - 4.0, PD_M2_Y + 4.0, PD_WALL_TOP, PD_WALL_TOP + 3.2, r=4.0, segs=16)
    pd_clamp = create_mesh_obj("05C_PD_Clamp", bm_cl, col, mats["braun_shell"])
    # 下伸 0.65mm 压垫 (Z=43.55..44.5, 宽 9.6mm) 精准压在不锈钢 Type-C 壳上方 (留 +0.19mm 防压裂余量, 兼容 1.2/1.6mm 板厚!)
    apply_bool_list(pd_clamp, [bm_box(PCBA_CX - 4.8, PCBA_CX + 4.8, 287.2, PD_M2_Y + 3.8, 43.55, PD_WALL_TOP + 0.5)], 'UNION', col)
    apply_bool_list(pd_clamp, [bm_cylinder((mx, PD_M2_Y, PD_WALL_TOP + 1.6), 1.20, 6.0, segments=20) for mx in PD_M2_XS], 'DIFFERENCE', col)

    # --- 05A2 右翼纯平内嵌顶盖 (73.6 × 225.6 × 13.5 mm, 底面 100% 纯平无前槽, 导出自动放平 Z=0 100% 零支撑!) ---
    lx0, lx1 = LID_X0 + LID_CLR, LID_X1 - LID_CLR
    ly0, ly1 = LID_Y0 + LID_CLR, LID_Y1 - LID_CLR
    bm_lid = bmesh.new()
    vs_l = [
        bm_lid.verts.new((lx0, ly0, z_top(ly0) - LID_T)), bm_lid.verts.new((lx1, ly0, z_top(ly0) - LID_T)),
        bm_lid.verts.new((lx1, ly1, z_top(ly1) - LID_T)), bm_lid.verts.new((lx0, ly1, z_top(ly1) - LID_T)),
        bm_lid.verts.new((lx0, ly0, z_top(ly0))),         bm_lid.verts.new((lx1, ly0, z_top(ly0))),
        bm_lid.verts.new((lx1, ly1, z_top(ly1))),         bm_lid.verts.new((lx0, ly1, z_top(ly1))),
    ]
    for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(0,4,7,3),(1,2,6,5)]:
        bm_lid.faces.new([vs_l[i] for i in f])
    bmesh.ops.recalc_face_normals(bm_lid, faces=bm_lid.faces)
    up_lid = create_mesh_obj("05A2_Right_Wing_Top_Lid", bm_lid, col, mats["braun_shell"])

    cuts_lid = [
        # 顶面海绵 U 型槽 + 10.5mm 扩压槽 (底留 3.0mm 气密实心壁, 放平打印时均朝正上方 0 支撑!)
        bm_slope_u_groove(X2 - 1.0, SEAL_X1, SEAL_Y0, SEAL_Y1, 'L', col),
        bm_slope_groove_strip(SPREAD_R0 - 1.0, SPREAD_R1, SPREAD_Y0, SPREAD_Y1, depth=10.5),
    ]
    # 底面 4 颗 M3×4 热熔螺母盲孔 (垂直于纯平底面, 深 6.5mm, 顶部余 ≥ 5.2mm 实体绝不穿顶!)
    for (tx, ty) in LID_M3_PTS:
        p_in = Vector((tx, ty, z_top(ty) - LID_T)) + n_top * 2.5
        cuts_lid.append(bm_cylinder(p_in, 2.05, 8.0, segments=20, rot_euler=lid_rot))
    apply_bool_list(up_lid, cuts_lid, 'DIFFERENCE', col)

    # --- 05B 右翼冰川透明浅蓝底盖 (V5.18 做法2: 5mm晶透薄壁掏空风道壳 + 4颗全高Z=6..38主板立柱 + 5颗连墙M3螺柱 + 经典封闭半圆跑道窗C, 体积直降-66%!) ---
    WING_WALL_T = 5.0
    WING_FLOOR_Z = Z_BASE_BOT + 3.5  # 9.5mm 实心底板
    bm_bot = bm_box(X2, X3, Y_FRONT, Y_TOTAL, Z_BASE_BOT, Z_SPLIT)
    bot = create_mesh_obj("05B_Right_Elec_Wing_Bottom", bm_bot, col, mats["ice_blue_petg"])
    bevel_selected_outer_edges(
        bot,
        lambda e: all(abs(v.co.x - X3) < 0.01 and abs(v.co.y - Y_TOTAL) < 0.01 for v in e.verts),
        width=3.2, segments=1, profile=0.5
    )
    # 1) 掏空内部变成敞口大风道托盘 (底风顺带给上方 V2.8/V2.9 主板及 MINI560 背面被动散热, 负压进风区零正压漏风!)
    apply_bool_list(bot, [bm_box(X2 + WING_WALL_T, X3 - WING_WALL_T, Y_FRONT + WING_WALL_T, Y_TOTAL - WING_WALL_T, WING_FLOOR_Z, Z_SPLIT + 2.0)], 'DIFFERENCE', col)

    # 2) 融合 5 颗全高 Ø11mm M3 螺柱(带连墙筋) + 4 颗全高 Z=6..38mm Ø9.6mm 主板立柱 (严格 58.0×82.0 mm 孔距, 100% 单壳连通 0 支撑!)
    boss_05b = []
    for (mx, my) in RIGHT_WING_M3_PTS:
        boss_05b.append(bm_cylinder((mx, my, (Z_BASE_BOT + Z_SPLIT) / 2.0), 5.5, Z_SPLIT - Z_BASE_BOT, segments=24))
        if abs(my - 62.0) < 1.0:
            boss_05b.append(bm_box(mx - 4.0, mx + 4.0, Y_FRONT + 2.0, my, Z_BASE_BOT, Z_SPLIT))
        if abs(mx - X2) < 25.0:
            boss_05b.append(bm_box(X2 + 2.0, mx, my - 3.0, my + 3.0, Z_BASE_BOT, Z_SPLIT))
        elif abs(X3 - mx) < 25.0:
            boss_05b.append(bm_box(mx, X3 - 2.0, my - 3.0, my + 3.0, Z_BASE_BOT, Z_SPLIT))
    for (px, py) in CARRIER_M3_PTS:
        boss_05b.append(bm_cylinder((px, py, (Z_BASE_BOT + Z_SPLIT + CARRIER_STANDOFF_H) / 2.0), 4.8, (Z_SPLIT + CARRIER_STANDOFF_H) - Z_BASE_BOT, segments=24))
    apply_bool_list(bot, boss_05b, 'UNION', col)

    # 3) 4 颗主板 M3×4 热熔螺母盲孔 + 内外 5mm 薄壁 4 扇经典半圆跑道窗 C + TPU 脚垫沉槽 + 5 颗 45° 自支撑 M3 沉头孔
    cuts_bot = [
        bm_cylinder((px, py, Z_SPLIT + CARRIER_STANDOFF_H - 3.25), 2.05, 6.8, segments=20)
        for (px, py) in CARRIER_M3_PTS
    ]
    for sy_c in (92.0, 142.0, 192.0, 242.0):
        cuts_bot.append(bm_stadium_x(X2 - 2.0, X2 + WING_WALL_T + 2.0, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
        cuts_bot.append(bm_stadium_x(X3 - WING_WALL_T - 2.0, X3 + 2.0, sy_c, VENT_Z_CENTER, FRONT_VENT_H, 38.0))
    for fy in (74.0, 264.0):
        cuts_bot.append(bm_box(X3 - 55.0, X3 - 31.0, fy - 12.0, fy + 12.0, Z_BASE_BOT - 1.0, Z_BASE_BOT + 1.5))
    m3_hole_profile = [
        (3.3, Z_BASE_BOT - 1.0),
        (3.3, 23.0),
        (1.75, 24.55),
        (1.75, Z_SPLIT + 1.0),
    ]
    for mx, my in RIGHT_WING_M3_PTS:
        cuts_bot.append(bm_revolved_hole(mx, my, m3_hole_profile, segments=20))
    apply_bool_list(bot, cuts_bot, 'DIFFERENCE', col)
    return up_frame, up_lid, bot, pd_clamp


# ==============================================================================
# 6. 前部对称三段 (86 + 248 + 86 = 420mm)
#    06 左前感温声学面板 (Braun 6x4 圆形微孔点阵 + 博朗橙状态点!)
#    07 中前极简进风/抽屉横梁
#    08 右前精密操控盒 (1.77" 黑化屏 + Braun 橙线 CNC 旋钮!)
# ==============================================================================
def build_front_modules(col, mats):
    slope_rot = (math.pi / 4.0, 0.0, 0.0)
    n_out = Vector((0.0, -math.sqrt(0.5), math.sqrt(0.5)))
    t_up = Vector((0.0, math.sqrt(0.5), math.sqrt(0.5)))

    # --- 06 左前段 (86 x 52 x 50 mm, V5.8: 严禁倒角 Y=52 对接棱与 Z=6 底棱! 3.2mm 45° 外斜棱与 04A 无缝贯通 + 45°贴床防卷边!) ---
    obj_fl = create_mesh_obj("06_Front_Left_Corner", bm_front_console_prism(X0, X1), col, mats["braun_shell"])
    bevel_selected_outer_edges(
        obj_fl,
        lambda e: all(abs(v.co.x - X0) < 0.01 for v in e.verts)
        and not all(abs(v.co.z - Z_BASE_BOT) < 0.01 for v in e.verts)
        and not all(abs(v.co.y - Y_FRONT) < 0.01 for v in e.verts),
        width=3.2, segments=1, profile=0.5
    )
    cuts_fl = [
        # 背面 2 颗 M3 盲孔螺母 (与 04A 底部口袋精确对齐! V5.4 已取消底面RGB槽, 底面100%平整实心!)
        bm_cylinder((X0 + 22.0, Y_FRONT - 3.0, Z_SPLIT + 7.5), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)),
        bm_cylinder((X1 - 22.0, Y_FRONT - 3.0, Z_SPLIT + 7.5), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)),
    ]
    # Dieter Rams SK4/TP1 标志性 7x4 圆形秩序微孔阵列 (精准居中于 X=43.0, 视觉高度与右侧 1.77" 屏严格齐平!)
    p_grid_c = Vector((X0 + X_WING / 2.0 - 4.0, CONSOLE_MID_Y, CONSOLE_MID_Z))
    for gx in range(-3, 4):
        for gy in range(-1, 3):
            hp = p_grid_c + Vector((gx * 6.0, 0, 0)) + t_up * ((gy - 0.5) * 6.0)
            cuts_fl.append(bm_cylinder(hp, 1.5, 10.0, segments=16, rot_euler=slope_rot))
    # 左侧经典博朗橙色标识圆槽 (Ø6mm x 深1.2mm 嵌饰位, 平衡右侧旋钮视觉重心!)
    p_badge = Vector((X0 + X_WING - 14.0, CONSOLE_MID_Y, CONSOLE_MID_Z))
    cuts_fl.append(bm_cylinder(p_badge + n_out * 0.4, 3.2, 3.2, segments=24, rot_euler=slope_rot))
    apply_bool_list(obj_fl, cuts_fl, 'DIFFERENCE', col)

    # --- 07 中前滤网横梁 (248 x 52 x 50 mm, 方案A: 极简锐角双平行通长直槽, 02内藏深炭黑加强筋不可见, 底面100%实心!) ---
    obj_fc = create_mesh_obj("07_Front_Center_Bar", bm_front_console_prism(X1, X2), col, mats["braun_shell"])
    cuts_fc = [
        bm_box(DRAWER_X0 - 0.5, DRAWER_X1 + 0.5, -2.0, Y_FRONT + 2.0, 25.3, 34.8),
        bm_box(DRAWER_X0 - 0.5, DRAWER_X1 + 0.5, -2.0, Y_FRONT + 2.0, 10.5, 22.5),
        # 对称 TPU 防滑挡脚插槽 (距中心 X=210 各 ±60mm!)
        bm_box(X_CENTER - 80.0, X_CENTER - 40.0, Y_SLOPE_END - 5.0, Y_SLOPE_END + 1.0, Z_FRONT_TOP - 4.0, Z_FRONT_TOP + 3.0),
        bm_box(X_CENTER + 40.0, X_CENTER + 80.0, Y_SLOPE_END - 5.0, Y_SLOPE_END + 1.0, Z_FRONT_TOP - 4.0, Z_FRONT_TOP + 3.0),
        # 背面 3 颗对称 M3 盲孔螺母
        bm_cylinder((X1 + 30.0, Y_FRONT - 3.0, Z_SPLIT + 8.5), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)),
        bm_cylinder((X_CENTER, Y_FRONT - 3.0, Z_SPLIT + 8.5), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)),
        bm_cylinder((X2 - 30.0, Y_FRONT - 3.0, Z_SPLIT + 8.5), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)),
    ]
    apply_bool_list(obj_fc, cuts_fc, 'DIFFERENCE', col)

    # --- 08 右前精密操控盒 (86 x 52 x 50 mm, V5.8: 正面100%纯平零凹陷支持45°贴床免支撑打印 + 3.2mm 45°外棱与05A无缝贯通!) ---
    obj_fr = create_mesh_obj("08_Front_Right_Console", bm_front_console_prism(X2, X3), col, mats["braun_shell"])
    bevel_selected_outer_edges(
        obj_fr,
        lambda e: all(abs(v.co.x - X3) < 0.01 for v in e.verts)
        and not all(abs(v.co.z - Z_BASE_BOT) < 0.01 for v in e.verts)
        and not all(abs(v.co.y - Y_FRONT) < 0.01 for v in e.verts),
        width=3.2, segments=1, profile=0.5
    )

    cuts_fr = []
    # 严格平行于 45° 前斜面的 5 顶点梯形内腔 (前壁恒定保留 4.2mm 实体绝不穿出正面, V5.12 底板加厚至 3.0mm(Z=9.0) 配合双自支撑斜拱检修窗与中央 T 型肋, 兼顾极高刚度与烙铁/螺丝刀90°直达!)
    bm_cav08 = bmesh.new()
    cav_prof_yz = [
        (4.2, Z_BASE_BOT + 3.0),   # (4.2, 9.0) 距前竖面4.2mm、底面闭环桁架框厚 3.0mm (15层实心!)
        (Y_FRONT + 2.0, Z_BASE_BOT + 3.0),
        (Y_FRONT + 2.0, 44.35),    # V5.14 背后滑入窗顶界微抬至 Z=44.35 (适配实测 31mm 上下孔距+35.2mm玻璃槽+烙铁净空, 距 Z=48.0 M3孔仍留 1.60mm 实心桥!)
        (44.35 - 8.06, 44.35),     # (36.29, 44.35) 严格平行 45° 正面内缩 4.2mm 垂直壁厚!
        (4.2, 4.2 + 8.06),         # (4.2, 12.26) 与前竖壁平滑相交
    ]
    vL08 = [bm_cav08.verts.new((X2 + 3.4, y, z)) for (y, z) in cav_prof_yz]
    vR08 = [bm_cav08.verts.new((X3 - 3.4, y, z)) for (y, z) in cav_prof_yz]
    bm_cav08.faces.new(list(reversed(vL08)))
    bm_cav08.faces.new(vR08)
    for i in range(len(cav_prof_yz)):
        j = (i + 1) % len(cav_prof_yz)
        bm_cav08.faces.new([vL08[i], vL08[j], vR08[j], vR08[i]])
    bmesh.ops.recalc_face_normals(bm_cav08, faces=bm_cav08.faces)
    cuts_fr.append(bm_cav08)

    # V5.13 迪特·拉姆斯极简严格对称底面检修窗: 单一居中大长方形开孔 (X: 337.4..416.6 宽79.2mm, 左右边距严格各 3.4mm; Y: 10.0..42.0 深32.0mm, 前后底梁严格各 10.0mm!)
    # 四边全闭环 3.0mm 实心框架, 全部 4 颗 M2 孔烙铁/螺丝刀 90° 垂直畅通直达, 切片开"仅在打印板上"树状支撑即可干净托住后横梁!
    cuts_fr.append(bm_box(X2 + 3.4, X3 - 3.4, 10.0, 42.0, Z_BASE_BOT - 1.5, Z_BASE_BOT + 3.6))

    # V5.14 按用户实测修正 (实测液晶框 46.9×34.5mm, 四孔中心距 51.50×31.00mm, EC11 浅槽 0.50mm, 扩大 Pin1~8 引脚槽):
    # 1) 液晶玻璃局部下沉槽放宽至 47.40×35.20 mm (比实测 46.9×34.5 富余 +0.50/+0.70 mm 抵消打印收缩, 外壁保持 2.00mm!)
    # 2) Pin 1~8 正面焊点/引脚避让槽扩大至 4.40×24.20×1.80 mm (居中 dx=-26.75, 距外表面留 2.40mm 实心壁, PCB 正面净空达 2.05mm!)
    p_tft_center = Vector((CONSOLE_TFT_PCB_X, CONSOLE_MID_Y, CONSOLE_MID_Z))
    cuts_fr.append(bm_oriented_box(p_tft_center - n_out * 3.30, (47.40, 35.20, 2.60), slope_rot))
    p_pin_relief = p_tft_center + Vector((-26.75, 0.0, 0.0)) - n_out * 3.50
    cuts_fr.append(bm_oriented_box(p_pin_relief, (4.40, 24.20, 2.20), slope_rot))

    # V5.14 裸屏直装: 正面 100% 纯平零凹陷! 仅保留干净 35.4×28.4mm 视窗通孔 (A.A 35.04×28.03 居中, 视窗井深 2.20mm!)
    p_scr = Vector((CONSOLE_SCR_X, CONSOLE_MID_Y, CONSOLE_MID_Z))
    cuts_fr.append(bm_oriented_box(p_scr, (SCREEN_WIN_W, SCREEN_WIN_H, 16.0), slope_rot))

    # 裸 EC11 编码器面板螺纹直装开孔 (V5.14: 内侧防转方槽改浅至 0.50mm [d=3.70..4.20], 正面保留 3.70mm 实心强壁!)
    p_knob = Vector((CONSOLE_KNOB_X, CONSOLE_MID_Y, CONSOLE_MID_Z))
    cuts_fr.append(bm_cylinder(p_knob, 3.6, 18.0, segments=32, rot_euler=slope_rot))
    cuts_fr.append(bm_oriented_box(p_knob - n_out * 4.45, (12.4, 12.4, 1.50), slope_rot))

    # 背面 2 颗 M3 盲孔螺母 (Z=48.2mm, 与 05A 前壁通孔精准对齐!)
    for mx in (X2 + 22.0, X3 - 22.0):
        cuts_fr.append(bm_cylinder((mx, Y_FRONT - 3.0, Z_SPLIT + 13.0), 2.05, 7.0, segments=20, rot_euler=(math.pi/2, 0, 0)))

    apply_bool_list(obj_fr, cuts_fr, 'DIFFERENCE', col)

    # V5.14 1.8" ST7735 四颗低矮 M2 热熔螺柱 (严格按实测更新为 51.50 × 31.00 mm 中心距, dx=±25.75, dy=±15.50!)
    # 装机方向: Pin 1~8 排针朝左(-X); 柱径 Ø4.04mm (r=2.02, 距 47.40mm 玻璃槽边缘留净隙无悬边!)
    # 柱高 0.25mm (-n_out*4.20 -> -n_out*4.45), 贴合 2.25mm 屏厚+2.00mm薄壁+0.20mm缓冲; 盲孔深 3.20mm (正面留 1.25mm 实心壁)!
    p_scr_boss = p_tft_center - n_out * 4.075
    boss_list = []
    hole_list = []
    for dx in (-25.75, 25.75):
        for dy in (-15.50, 15.50):
            bp = p_scr_boss + Vector((dx, 0, 0)) + t_up * dy
            boss_list.append(bm_cylinder(bp, 2.02, 0.75, segments=20, rot_euler=slope_rot))
            hp = p_tft_center + Vector((dx, 0, 0)) + t_up * dy - n_out * 3.15
            hole_list.append(bm_cylinder(hp, 1.45, 3.80, segments=16, rot_euler=slope_rot))
    # V5.13 后底横梁内侧 L 型隐藏加强筋 (Y=48.5..52.0 × Z=8.5..12.0 贯通 X=337..417, 外观看不见, 将后闭环横梁抗弯刚度提升 8 倍!)
    boss_list.append(bm_box(X2 + 3.0, X3 - 3.0, 48.5, Y_FRONT, Z_BASE_BOT + 2.5, Z_BASE_BOT + 6.0))
    apply_bool_list(obj_fr, boss_list, 'UNION', col)
    apply_bool_list(obj_fr, hole_list, 'DIFFERENCE', col)

    return obj_fl, obj_fc, obj_fr


# ==============================================================================
# 7. V5.16 白色 95A TPU 脚垫/挡板内嵌缓冲垫/过线塞 (09) + 透明浅蓝 PETG 前挡板外壳 (11)
#    - 11_Front_Stoppers_PETG: 直插现有 07 插槽 (免重打 07!), 内侧(+Y面向笔记本)挖 33.4×5.5×3.0mm 凹槽
#    - 09_TPU_Feet_and_Stops: 4 颗白 TPU 脚垫 + 2 颗白 TPU 内嵌缓冲垫 (33.2×5.3×3.8mm 深嵌2.9mm+凸出0.9mm) + 1 颗过线塞
# ==============================================================================
def build_tpu_parts(col, mats):
    tpu_bms = []
    # 4颗对称白色 TPU 脚垫 (X=43 和 X=377, 居中于左右翼!)
    for fx in (X0 + X_WING/2.0, X2 + X_WING/2.0):
        for fy in (74.0, 264.0):
            tpu_bms.append(bm_box(fx - 11.7, fx + 11.7, fy - 11.7, fy + 11.7, 0.0, Z_BASE_BOT + 1.2))
    # 2颗对称白色 TPU 防滑缓冲嵌垫 (33.2×5.3×3.8mm, 紧配嵌入 11 透明浅蓝挡板内侧凹槽 2.9mm + 凸出 +Y 0.9mm 贴护 R9000P!)
    for sx0, sx1 in [(X_CENTER - 79.7, X_CENTER - 40.3), (X_CENTER + 40.3, X_CENTER + 79.7)]:
        bm_pad = bm_box(sx0 + 3.1, sx1 - 3.1, Y_SLOPE_END - 2.2, Y_SLOPE_END + 1.6, Z_FRONT_TOP + 1.6, Z_FRONT_TOP + 6.9)
        rear_edges = [e for e in bm_pad.edges if all(abs(v.co.y - (Y_SLOPE_END + 1.6)) < 0.01 for v in e.verts)]
        bmesh.ops.bevel(bm_pad, geom=rear_edges, offset=0.4, segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm_pad, faces=bm_pad.faces)
        tpu_bms.append(bm_pad)
    # 过线塞 (精确对齐高位过线口 Y=247.5..265.5, Z=65.6..74.1)
    tpu_bms.append(bm_box(X2 - 2.0, X2 + 2.0, CABLE_Y0 + 0.3, CABLE_Y1 - 0.3, CABLE_Z0 + 0.3, CABLE_Z1 - 0.3))

    obj_tpu = create_mesh_obj("09_TPU_Feet_and_Stops", merge_bms(tpu_bms), col, mats["tpu_white"])
    return obj_tpu


def build_front_stoppers_petg(col, mats):
    """V5.16 2× 透明浅蓝 PETG 前防滑挡板外壳 (39.4×5.4×12.0mm, 顶 0.8mm 45°倒角, 内侧 +Y 精挖 33.4×5.5×3.0mm 白TPU凹槽!)"""
    body_bms = []
    cut_bms = []
    for sx0, sx1 in [(X_CENTER - 79.7, X_CENTER - 40.3), (X_CENTER + 40.3, X_CENTER + 79.7)]:
        bm_s = bm_box(sx0, sx1, Y_SLOPE_END - 4.7, Y_SLOPE_END + 0.7, Z_FRONT_TOP - 3.5, Z_FRONT_TOP + 8.5)
        top_edges = [e for e in bm_s.edges if all(abs(v.co.z - (Z_FRONT_TOP + 8.5)) < 0.01 for v in e.verts)]
        bmesh.ops.bevel(bm_s, geom=top_edges, offset=0.8, segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
        body_bms.append(bm_s)
        # 面向笔记本内侧 (+Y) 挖 33.4 × 5.5 × 3.0 mm 凹槽 (正面留 2.4mm 透光冰蓝壁!)
        cut_bms.append(bm_box(sx0 + 3.0, sx1 - 3.0, Y_SLOPE_END - 2.3, Y_SLOPE_END + 2.0, Z_FRONT_TOP + 1.5, Z_FRONT_TOP + 7.0))

    obj_stop = create_mesh_obj("11_Front_Stoppers_PETG", merge_bms(body_bms), col, mats["ice_blue_petg"])
    apply_bool_list(obj_stop, cut_bms, 'DIFFERENCE', col)
    return obj_stop


def build_filter_mesh_insert(col, mats):
    """V5.19 透明浅蓝 PETG 可水洗 3D 打印编织防尘滤网片 (211.2 × 211.2 × 1.0 mm)
    - 精准落入 03 抽屉 212.0 × 212.0 × 3.5 mm 沉台 (四周留 0.4 mm 舒适间隙, 亦可兼作静电无纺布/尼龙网压框!)
    - 前缘居中设 24 × 3.2 mm 浅指抠槽 (Y=64.4..67.6, 严格位于 Y=68.0 开窗之前, 100% 零旁路漏灰且方便指甲拎出清洗!)
    - 切片参数 (3MF已内置): 顶层=0 / 底层=0 / 6 层墙(2.5mm实心外框) / 32% 交替直线 Rectilinear(0°, 关合并填充) -> 零交叉编织网!
    """
    bm_m = bm_box(DRAWER_X0 + 4.4, DRAWER_X1 - 4.4, 64.4, 275.6, 31.2, 32.2)
    obj_mesh = create_mesh_obj("12_Filter_Mesh_Insert", bm_m, col, mats["ice_blue_petg"])
    # 前缘浅指抠槽 (两端圆角胶囊形, 深 3.2mm 不越过 Y=68.0 抽屉实心前边!)
    cut_notch = bm_box(X_CENTER - 10.0, X_CENTER + 10.0, 62.0, 67.6, 30.0, 33.5)
    c_l = bm_cylinder((X_CENTER - 10.0, 64.4, 31.7), 3.2, 3.5, segments=24)
    c_r = bm_cylinder((X_CENTER + 10.0, 64.4, 31.7), 3.2, 3.5, segments=24)
    apply_bool_list(obj_mesh, [cut_notch, c_l, c_r], 'DIFFERENCE', col)
    return obj_mesh


# ==============================================================================
# 7B. 10_EC11_Braun_Knob — 迪特·拉姆斯 36 细竖纹 AMS 齐平双色旋钮 (V5.16 实打精修版, 100% 零支撑!)
#     严格按用户实拍 20mm 半轴 EC11 (Ø6.0 / D扁 4.5 / SW 0.4±0.2mm / M7螺母+平垫片) + 拓竹实打试装反馈精修:
#       - 低矮紧凑外形: Ø20.0 × H 16.6 mm (顶部双色实体盖由 3.7mm 削薄至 1.70mm = 1.06mm炭黑 + 0.64mm齐平橙嵌块, 装机总高骤降 2.0mm!)
#       - 完整罩住 M7 螺母: z_stop=14.90mm -> 装到 15.5mm 半轴自动仅留 0.60mm 极细悬浮阴影缝, 彻底吞没 M7 螺母与垫片且满足 0.4±0.2mm 按压行程不蹭壳!
#       - 紧配 D 轴孔: 针对拓竹高精度实打由 Ø6.28×4.74 收紧至 Ø6.12×4.57 mm (收紧 -0.16/-0.17mm), 插拔紧实零晃动!
#       - 100% 免支撑内腔: Ø15.0×3.10mm 螺母避让腔 -> Ø6.12 (44.6°圆锥) -> D扁 4.57mm (44.1°自引导斜面) -> 5.70mm 精密直段 -> z=14.90mm 盲孔止位!
# ==============================================================================
def build_ec11_knob(col, mats):
    N = 216
    thetas = [2.0 * math.pi * i / N for i in range(N)]

    def circle_pts(r, z):
        return [(r * math.cos(th), r * math.sin(th), z) for th in thetas]

    def flute_pts(z, r_outer=10.00, depth=0.28, n_flutes=36):
        pts = []
        for th in thetas:
            r = r_outer - (depth * 0.5) * (1.0 - math.cos(n_flutes * th))
            pts.append((r * math.cos(th), r * math.sin(th), z))
        return pts

    def d_shaft_pts(z, r=3.06, y_flat=1.51):
        # Ø6.12 mm × 4.57 mm 扁宽 (按拓竹实打试装反馈收紧 -0.16/-0.17mm, 匹配 Ø6.0×4.5mm 金属半轴稳固紧配不晃动!)
        return [(r * math.cos(th), min(r * math.sin(th), y_flat), z) for th in thetas]

    # 从盲孔顶 (z=14.90) -> 内腔下沿 (z=0.00) -> 外壳底沿 (z=0.00) -> 外壳顶沿 (z=16.60) 单一连续闭环放样, 0 非流形边!
    rings_xyz = [
        d_shaft_pts(14.90, r=3.06, y_flat=1.51),   # 内盲孔止位顶 (装到 15.5mm 半轴自动仅留 0.60mm 极细缝, 完整罩住 M7 螺母!)
        d_shaft_pts(9.20,  r=3.06, y_flat=1.51),   # 5.70mm 精密紧配 D 轴直段
        circle_pts(3.06,   7.60),                  # 1.60mm 44.1° 自支撑 D 扁引导斜面
        circle_pts(7.50,   3.10),                  # 4.50mm 44.6° 自支撑圆锥过渡
        circle_pts(7.50,   0.00),                  # Ø15.0×3.10mm 螺母+垫片深避让底腔 (按下 0.55mm 仍完全避开 S11 螺母与 Ø13.5 垫片!)
        circle_pts(9.70,   0.00),                  # 底面贴床环 (118.8mm² 稳固贴床 + 0.30mm 防象脚倒角)
        circle_pts(10.00,  0.30),                  # 下光环起
        circle_pts(10.00,  1.90),                  # 下光环止 / 竖纹渐入起
        flute_pts(2.50,    10.00, 0.28, 36),       # 36 道博朗细竖纹下端
        flute_pts(14.70,   10.00, 0.28, 36),       # 36 道博朗细竖纹上端 (12.2mm 舒适捏持区)
        circle_pts(10.00,  15.30),                 # 竖纹渐出止
        circle_pts(10.00,  15.60),                 # 顶面 1.00mm 45° 利落直倒角起
        circle_pts(9.00,   16.60),                 # 顶面平顶外沿 (总高 16.60mm, 顶盖薄至 1.70mm!)
    ]

    bm = bmesh.new()
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings_xyz]
    # 盲孔平顶封口 (4.57mm 极短微桥)
    bm.faces.new(list(reversed(v_rings[0])))
    # 连续管壁/底环/外壁四边形带
    for r_idx in range(len(v_rings) - 1):
        r0 = v_rings[r_idx]
        r1 = v_rings[r_idx + 1]
        for i in range(N):
            j = (i + 1) % N
            bm.faces.new([r0[i], r0[j], r1[j], r1[i]])
    # 顶面平顶封口
    bm.faces.new(v_rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    knob_obj = create_mesh_obj("10_EC11_Braun_Knob", bm, col, mats["ice_blue_petg"])

    # 顶面博朗标志性齐平双色镶嵌槽 (1.40 × 5.80 × 深 0.64 mm: 0.16mm正好4层 / 0.12mm约5~6层实心不透底, 槽底保留 1.06mm 坚固实体壁!)
    groove_bm = bm_box(-0.70, 0.70, 1.50, 7.30, 15.96, 17.60)
    apply_bool(knob_obj, groove_bm, 'DIFFERENCE', col)

    # 配套 AMS 双色齐平博朗橙嵌块 (与凹槽 0.00mm 无缝契合, 顶面 Z=16.60mm 与炭黑本体严格齐平, 双色打印熔融一体!)
    inlay_bm = bm_box(-0.70, 0.70, 1.50, 7.30, 15.96, 16.60)
    inlay_obj = create_mesh_obj("10_EC11_Braun_Knob_Orange_Inlay", inlay_bm, col, mats["braun_orange"])

    # 摆放到 08 前控面板真实装配位置 (沿 +n_out 仅留 0.60mm 极细悬浮按压缝, 完整罩住 M7 螺母!)
    slope_rot = (math.pi / 4.0, 0.0, 0.0)
    n_out = Vector((0.0, -math.sqrt(0.5), math.sqrt(0.5)))
    base_loc = Vector((CONSOLE_KNOB_X, CONSOLE_MID_Y, CONSOLE_MID_Z)) + n_out * 0.60
    knob_obj.location = base_loc
    knob_obj.rotation_euler = slope_rot
    inlay_obj.location = base_loc
    inlay_obj.rotation_euler = slope_rot
    return knob_obj, inlay_obj


# ==============================================================================
# 8. 硬件参考件 + Braun 经典点睛元素 (橙色指示点 + 橙色指针线旋钮 + 绝对对称海绵框!)
# ==============================================================================
def build_b12e_fan_visual(name, cx, cy, z_bot, col, mats):
    frame_obj = create_mesh_obj(name + "_Frame", bm_box(cx - 60, cx + 60, cy - 60, cy + 60, z_bot, z_bot + FAN_THICK), col, mats["fan_frame"])
    apply_bool(frame_obj, bm_cylinder((cx, cy, z_bot + FAN_THICK/2), 56.5, FAN_THICK + 4.0, segments=48), 'DIFFERENCE', col)
    hub_bm = bm_cylinder((cx, cy, z_bot + FAN_THICK/2), 20.0, 20.0, segments=36)
    blades = [hub_bm]
    for i in range(9):
        ang = i * (2.0 * math.pi / 9.0)
        bx = cx + math.cos(ang) * 36.0
        by = cy + math.sin(ang) * 36.0
        blades.append(bm_oriented_box((bx, by, z_bot + FAN_THICK/2), (35.0, 14.0, 2.2), (0.48, 0.0, ang)))
    blade_obj = create_mesh_obj(name + "_Rotor", merge_bms(blades), col, mats["fan_blade"])
    return frame_obj, blade_obj


def build_hardware_visuals(col, mats):
    # 双 B12E 稳稳落于 01A 底置 4mm 水平风扇安装托板之上 (Z=39.1..64.7, 0.0mm³碰撞!)
    build_b12e_fan_visual("HW_Thermalright_B12E_L", FAN1_X, FAN_Y_CENTER, FAN_Z_BOT + 0.1, col, mats)
    build_b12e_fan_visual("HW_Thermalright_B12E_R", FAN2_X, FAN_Y_CENTER, FAN_Z_BOT + 0.1, col, mats)

    # 100% 绝对居中对称 356×178 mm 记忆海绵密封框 (中心 X=210.0, 左右距壳边严格各 32.0mm!)
    tilt_rad = math.radians(TILT_DEG)
    foam_h = 12.5
    yc_m = (SEAL_Y0 + SEAL_Y1) / 2.0
    zc_m = z_top(yc_m) - 1.30 + foam_h / 2.0
    w_out = SEAL_W - 0.8
    len_y_out = (SEAL_Y1 - SEAL_Y0 - 1.0) / COS_TILT
    foam_obj = create_mesh_obj(
        "HW_Memory_Foam_Seal",
        bm_oriented_box((X_CENTER, yc_m, zc_m), (w_out, len_y_out, foam_h), (tilt_rad, 0, 0)),
        col, mats["foam"]
    )
    apply_bool(
        foam_obj,
        bm_oriented_box((X_CENTER, yc_m, zc_m), (w_out - 29.2, len_y_out - 29.2, foam_h + 6.0), (tilt_rad, 0, 0)),
        'DIFFERENCE', col
    )

    # (原 HW_Nylon_Dust_Mesh 占位片已由可打印的 12_Filter_Mesh_Insert 透明浅蓝编织滤网片替代!)

    # --- V5.10 四合一双路 ARGB 扩展母板实景可视化 (V2.8 66×90mm 锁在 05B 四颗 58×82 M3 螺柱上, 严格对齐 Gerber V2.8 实测坐标, 0 碰撞!) ---
    z_pcb = Z_SPLIT + CARRIER_STANDOFF_H + 0.05  # 38.05
    create_mesh_obj("HW_Carrier_PCB_66x90", bm_box(CARRIER_X0, CARRIER_X1, CARRIER_Y0, CARRIER_Y1, z_pcb, z_pcb + 1.6), col, mats["pcb_dark"])
    # 1) 欣薇 ESP32-S3-N16R8 (单排母 25.40mm, 真实外框 X_pcb=33.53..61.47, Y_pcb=22.70..79.85 -> 3D X=378.53..406.47, Y=184.15..241.30, 天线朝 -Y!)
    create_mesh_obj("HW_ESP32_S3_DevKitC1", bm_box(CARRIER_X0 + 33.53, CARRIER_X0 + 61.47, CARRIER_Y1 - 79.85, CARRIER_Y1 - 22.70, z_pcb + 10.1, z_pcb + 11.7), col, mats["braun_dark"])
    create_mesh_obj("HW_ESP32_S3_Module", bm_box(CARRIER_X0 + 38.5, CARRIER_X0 + 56.5, CARRIER_Y1 - 76.0, CARRIER_Y1 - 56.0, z_pcb + 11.75, z_pcb + 15.15), col, mats["metal_silver"])
    # 2) 欣薇 MINI560 固定5V降压 (V2.8 实测外框 30×18mm 居中(21.20, 29.20) -> X_pcb=12.20..30.20, Y_pcb=14.20..44.20, 距 ESP32 净空 3.33mm!)
    create_mesh_obj("HW_MINI560_5V_Buck", bm_box(CARRIER_X0 + 12.20, CARRIER_X0 + 30.20, CARRIER_Y1 - 44.20, CARRIER_Y1 - 14.20, z_pcb + 1.7, z_pcb + 7.0), col, mats["pcb_blue"])
    # 3) 贴片铝电解电容 C1 (470uF/25V Ø10.0×10.5mm, V2.8 坐标 X_pcb=27.40, Y_pcb=6.90) & C4 (470uF/10V Ø6.3×7.7mm, X_pcb=5.20, Y_pcb=17.50)
    create_mesh_obj("HW_Cap_470uF_25V", bm_cylinder((CARRIER_X0 + 27.40, CARRIER_Y1 - 6.90, z_pcb + 1.7 + 5.25), 5.0, 10.5, segments=28), col, mats["metal_silver"])
    create_mesh_obj("HW_Cap_470uF_10V", bm_cylinder((CARRIER_X0 + 5.20, CARRIER_Y1 - 17.50, z_pcb + 1.7 + 3.85), 3.15, 7.7, segments=24), col, mats["metal_silver"])
    # 4) U_LVL SN74AHCT125N DIP-14 + IC座 (横置右下居中 X_pcb=47.50, Y_pcb=11.80, 19.3×9.6×7.0mm, 严密避开双 Type-C 插头下沿!)
    create_mesh_obj("HW_U_LVL_DIP14", bm_box(CARRIER_X0 + 47.50 - 9.65, CARRIER_X0 + 47.50 + 9.65, CARRIER_Y1 - 11.80 - 4.80, CARRIER_Y1 - 11.80 + 4.80, z_pcb + 1.7, z_pcb + 8.7), col, mats["braun_dark"])
    # 5) V5.22 CH224K Type-C PD 12V 诱骗器实景参考件 (23.0 × 11.0 × 1.6mm + 银色 Type-C 金属母座, 端面位于 Y=294.5!)
    y_pd1 = PD_Y_FRONT; y_pd0 = y_pd1 - 23.0
    pd_bms = [
        bm_box(PCBA_CX - 5.5, PCBA_CX + 5.5, y_pd0, y_pd1, PD_FLOOR_Z, PD_FLOOR_Z + 1.6),
        bm_box(PCBA_CX - 2.5, PCBA_CX + 2.5, y_pd0 + 9.0, y_pd0 + 14.0, PD_FLOOR_Z + 1.6, PD_FLOOR_Z + 3.1),
    ]
    create_mesh_obj("HW_CH224K_PD_Module", merge_bms(pd_bms), col, mats["braun_dark"])
    usbc_vis = create_mesh_obj(
        "HW_CH224K_TypeC_Shell",
        bm_stadium_y(PCBA_CX, y_pd1 - 7.4, y_pd1, PD_USBC_ZC, 3.26, 9.0),
        col, mats["metal_silver"]
    )
    apply_bool_list(usbc_vis, [bm_stadium_y(PCBA_CX, y_pd1 - 6.0, y_pd1 + 1.0, PD_USBC_ZC, 2.55, 8.30)], 'DIFFERENCE', col)

    slope_rot = (math.pi / 4.0, 0.0, 0.0)
    n_out = Vector((0.0, -math.sqrt(0.5), math.sqrt(0.5)))
    t_up = Vector((0.0, math.sqrt(0.5), math.sqrt(0.5)))

    # 左侧经典 Braun 橙色徽标圆点 (镶嵌于 06 左前板 Ø6mm 圆槽内, 点睛复古气息!)
    p_badge = Vector((X0 + X_WING - 14.0, CONSOLE_MID_Y, CONSOLE_MID_Z)) - n_out * 0.4
    create_mesh_obj("HW_Braun_Orange_Dot", bm_cylinder(p_badge, 2.9, 1.4, segments=24, rot_euler=slope_rot), col, mats["braun_orange"])

    # V5.11 方案 A: 1.8" ST7735 裸屏近表直装实测模型 (PCB 56.0×35.0×1.2mm 贴靠 0.25mm 矮螺柱 -n_out*4.50..-n_out*5.70, 0碰撞!)
    p_tft_pcb = Vector((CONSOLE_TFT_PCB_X, CONSOLE_MID_Y, CONSOLE_MID_Z)) - n_out * 5.10
    create_mesh_obj("HW_Xinwei_177_TFT_PCB", bm_oriented_box(p_tft_pcb, (56.0, 35.0, 1.2), slope_rot), col, mats["pcb_blue"])
    # 裸 EC11 编码器金属本体 (12.0×12.0×6.4mm 严密卡入 -n_out*3.70 浅 0.50mm 防转方槽内, 0碰撞!)
    p_ec11_body = Vector((CONSOLE_KNOB_X, CONSOLE_MID_Y, CONSOLE_MID_Z)) - n_out * 6.95
    create_mesh_obj("HW_EC11_Bare_Encoder", bm_oriented_box(p_ec11_body, (12.0, 12.0, 6.4), slope_rot), col, mats["metal_silver"])

    # V5.11 1.8" ST7735 有效显示区 A.A (35.04×28.03mm 精确居中于视窗 X=364.80, 玻璃正面 -n_out*2.20 紧贴 2.00mm 薄壁背面留 0.20mm 缓冲!)
    p_scr = Vector((CONSOLE_SCR_X, CONSOLE_MID_Y, CONSOLE_MID_Z)) - n_out * 2.20
    bm_scr = bmesh.new()
    hw, hh = 35.04 / 2.0, 28.03 / 2.0
    f = bm_scr.faces.new([
        bm_scr.verts.new((-hw, -hh, 0.0)), bm_scr.verts.new((hw, -hh, 0.0)),
        bm_scr.verts.new((hw, hh, 0.0)), bm_scr.verts.new((-hw, hh, 0.0)),
    ])
    uv_layer = bm_scr.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, [(0,0),(1,0),(1,1),(0,1)]):
        loop[uv_layer].uv = uv
    bmesh.ops.transform(bm_scr, matrix=Matrix.Translation(p_scr) @ Euler(slope_rot, 'XYZ').to_matrix().to_4x4(), verts=bm_scr.verts)
    create_mesh_obj("HW_TFT_177_Display", bm_scr, col, mats["screen_ui"])

    # (博朗橙指示线已升级为可打印双色齐平嵌件 10_EC11_Braun_Knob_Orange_Inlay, 归入 01_Printable_PETG!)


# ==============================================================================
# 9. 水密审计 & STL 导出
# ==============================================================================
def export_compact_plate_stl(name, bm_list, stl_path, tmp_col):
    obj = create_mesh_obj("_tmp_plate_" + name, merge_bms(bm_list), tmp_col)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    vol = bm.calc_volume(); bm.free()
    dims = obj.dimensions
    print(f"  {name:<30} | {dims.x:6.1f} x {dims.y:6.1f} x {dims.z:5.1f} mm | non-manifold: {non_manifold} | vol: {vol/1000:6.1f} cm³ | {'PASS' if non_manifold==0 and vol>0 and dims.x<=248 and dims.y<=248 else 'WARN'} (Plate STL)")
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(filepath=stl_path, export_selected_objects=True, global_scale=1.0, use_scene_unit=False, apply_modifiers=True)
    me = obj.data
    bpy.data.objects.remove(obj, do_unlink=True); bpy.data.meshes.remove(me, do_unlink=True)


def export_knob_dualcolor_3mf(knob_obj, inlay_obj, out_3mf_path):
    """导出标准 Core 3MF v1.2.3 双色多零件装配体 (Bambu Studio / OrcaSlicer 直接双击导入为单对象双零件并带炭黑+博朗橙色标!)"""
    import zipfile

    def mesh_to_3mf_xml(obj, obj_id, name, pindex):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        v_lines = [f'          <vertex x="{v.co.x:.5f}" y="{v.co.y:.5f}" z="{v.co.z:.5f}" />' for v in bm.verts]
        t_lines = []
        for f in bm.faces:
            vs = [v.index for v in f.verts]
            t_lines.append(f'          <triangle v1="{vs[0]}" v2="{vs[1]}" v3="{vs[2]}" pid="1" pindex="{pindex}" />')
        bm.free()
        return (
            f'    <object id="{obj_id}" name="{name}" type="model" pid="1" pindex="{pindex}">\n'
            f'      <mesh>\n'
            f'        <vertices>\n' + "\n".join(v_lines) + '\n        </vertices>\n'
            f'        <triangles>\n' + "\n".join(t_lines) + '\n        </triangles>\n'
            f'      </mesh>\n'
            f'    </object>'
        )

    obj2_xml = mesh_to_3mf_xml(knob_obj, 2, "10_EC11_Braun_Knob_Body", 0)
    obj3_xml = mesh_to_3mf_xml(inlay_obj, 3, "10_EC11_Braun_Knob_Orange_Inlay", 1)

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        '  <metadata name="Title">10_EC11_Braun_Knob_AMS_DualColor</metadata>\n'
        '  <metadata name="Designer">Plenum-84 / Mesh</metadata>\n'
        '  <resources>\n'
        '    <basematerials id="1">\n'
        '      <base name="PETG_Translucent_LightBlue" displaycolor="#8ED2FA" />\n'
        '      <base name="Braun_Orange" displaycolor="#E85A1B" />\n'
        '    </basematerials>\n'
        f'{obj2_xml}\n'
        f'{obj3_xml}\n'
        '    <object id="4" name="10_EC11_Braun_Knob_DualColor" type="model">\n'
        '      <components>\n'
        '        <component objectid="2" transform="1 0 0 0 1 0 0 0 1 0 0 0" />\n'
        '        <component objectid="3" transform="1 0 0 0 1 0 0 0 1 0 0 0" />\n'
        '      </components>\n'
        '    </object>\n'
        '  </resources>\n'
        '  <build>\n'
        '    <item objectid="4" transform="1 0 0 0 1 0 0 0 1 0 0 0" />\n'
        '  </build>\n'
        '</model>\n'
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />\n'
        '</Types>\n'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />\n'
        '</Relationships>\n'
    )
    with zipfile.ZipFile(out_3mf_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("3D/3dmodel.model", model_xml)
    print(f"  Exported Bambu AMS Dual-Color 3MF: {out_3mf_path}")


def export_heatset_modifier_for_obj(obj, tmp_col):
    """Export exact STL-space Bambu Studio modifier cylinders covering every M2/M3 heat-set insert boss."""
    mod_dir = os.path.join(os.path.dirname(OUT_DIR), "scratch", "heatset_mods")
    os.makedirs(mod_dir, exist_ok=True)
    tilt_rad = math.radians(TILT_DEG)
    n_top = Vector((0.0, -math.sin(tilt_rad), math.cos(tilt_rad)))
    lid_rot = (tilt_rad, 0.0, 0.0)
    slope_rot = (math.pi / 4.0, 0.0, 0.0)
    n_out = Vector((0.0, -math.sqrt(0.5), math.sqrt(0.5)))
    t_up = Vector((0.0, math.sqrt(0.5), math.sqrt(0.5)))

    bms = []
    if obj.name == "01A1_Core_Fan_Housing":
        for (mx, my) in CORE_M3_PTS:
            bms.append(bm_cylinder((mx, my, Z_SPLIT + 5.0), 6.5, 10.5, segments=24))
        for gx in (96.5, 323.5):
            for gy in (140.0, 270.0):
                gz = z_top(gy) - GRILLE_THICK - 3.5
                bms.append(bm_cylinder((gx, gy, gz), 5.0, 9.5, segments=20, rot_euler=(tilt_rad, 0, 0)))
    elif obj.name == "01C_Core_Front_Lid":
        for (tx, ty) in CORE_LID_M3_PTS:
            p_in = Vector((tx, ty, z_top(ty) - CORE_LID_T)) + n_top * 2.8
            bms.append(bm_cylinder(p_in, 6.5, 6.0, segments=24, rot_euler=lid_rot))
    elif obj.name == "04A1_Left_Wing_Frame":
        for (mx, my) in LEFT_WING_M3_PTS:
            bms.append(bm_cylinder((mx, my, Z_SPLIT + 5.0), 6.5, 10.5, segments=24))
    elif obj.name == "04A2_Left_Wing_Top_Lid":
        for (tx, ty) in [(11.0, 104.0), (75.0, 104.0), (11.0, 282.0), (75.0, 282.0)]:
            p_in = Vector((tx, ty, z_top(ty) - 13.5)) + n_top * 4.5
            bms.append(bm_cylinder(p_in, 6.5, 9.5, segments=24, rot_euler=lid_rot))
    elif obj.name == "05A1_Right_Wing_Frame":
        for (mx, my) in RIGHT_WING_M3_PTS:
            bms.append(bm_cylinder((mx, my, Z_SPLIT + 5.0), 6.5, 10.5, segments=24))
        for mx in PD_M2_XS:
            bms.append(bm_cylinder((mx, PD_M2_Y, PD_WALL_TOP - 2.4), 4.5, 5.4, segments=20))
    elif obj.name == "05A2_Right_Wing_Top_Lid":
        for (tx, ty) in [(345.0, 104.0), (409.0, 104.0), (345.0, 282.0), (409.0, 282.0)]:
            p_in = Vector((tx, ty, z_top(ty) - 13.5)) + n_top * 4.5
            bms.append(bm_cylinder(p_in, 6.5, 9.5, segments=24, rot_euler=lid_rot))
    elif obj.name == "05B_Right_Elec_Wing_Bottom":
        for (mx, my) in CARRIER_M3_PTS:
            bms.append(bm_cylinder((mx, my, Z_SPLIT + CARRIER_STANDOFF_H - 4.5), 5.5, 10.0, segments=24))
    elif obj.name == "06_Front_Left_Corner":
        for mx in (X0 + 22.0, X1 - 22.0):
            bms.append(bm_cylinder((mx, Y_FRONT - 4.5, Z_SPLIT + 7.5), 6.5, 10.0, segments=24, rot_euler=(math.pi/2, 0, 0)))
    elif obj.name == "07_Front_Center_Bar":
        for mx in (X1 + 30.0, X_CENTER, X2 - 30.0):
            bms.append(bm_cylinder((mx, Y_FRONT - 4.5, Z_SPLIT + 8.5), 6.5, 10.0, segments=24, rot_euler=(math.pi/2, 0, 0)))
    elif obj.name == "08_Front_Right_Console":
        for mx in (X2 + 22.0, X3 - 22.0):
            bms.append(bm_cylinder((mx, Y_FRONT - 4.5, Z_SPLIT + 13.0), 6.5, 10.0, segments=24, rot_euler=(math.pi/2, 0, 0)))
        p_tft_center = Vector((CONSOLE_TFT_PCB_X, CONSOLE_MID_Y, CONSOLE_MID_Z))
        for dx in (-25.75, 25.75):
            for dy in (-15.50, 15.50):
                hp = p_tft_center + Vector((dx, 0, 0)) + t_up * dy - n_out * 2.80
                bms.append(bm_cylinder(hp, 4.5, 5.2, segments=20, rot_euler=slope_rot))
    else:
        return

    bm_all = merge_bms(bms)
    # Apply the EXACT export matrix_world of obj so modifier STL shares identical coordinate frame!
    bmesh.ops.transform(bm_all, matrix=obj.matrix_world, verts=bm_all.verts)
    bmesh.ops.recalc_face_normals(bm_all, faces=bm_all.faces)
    mod_obj = create_mesh_obj(f"_tmp_mod_{obj.name}", bm_all, tmp_col)
    bpy.ops.object.select_all(action='DESELECT')
    mod_obj.select_set(True); bpy.context.view_layer.objects.active = mod_obj
    bpy.ops.wm.stl_export(filepath=os.path.join(mod_dir, f"{obj.name}_heatset_mod.stl"),
                          export_selected_objects=True, global_scale=1.0, use_scene_unit=False, apply_modifiers=True)
    me_m = mod_obj.data
    bpy.data.objects.remove(mod_obj, do_unlink=True)
    bpy.data.meshes.remove(me_m, do_unlink=True)


def audit_and_export_stls(printable_objs, tmp_col):
    print("\n================ V5.20 DIETER RAMS MANIFOLD & SINGLE-SHELL AUDIT ================")
    for obj in printable_objs:
        if obj.name in ("09_TPU_Feet_and_Stops", "11_Front_Stoppers_PETG"):
            continue
        bm = bmesh.new(); bm.from_mesh(obj.data); bm.edges.ensure_lookup_table()
        non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
        vol = bm.calc_volume()
        vis = set(); shells = 0
        for v in bm.verts:
            if v.index in vis: continue
            shells += 1; st = [v]; vis.add(v.index)
            while st:
                c = st.pop()
                for e in c.link_edges:
                    ov = e.other_vert(c)
                    if ov.index not in vis: vis.add(ov.index); st.append(ov)
        bm.free()
        dims = obj.dimensions
        fits = (dims.x <= 248.5 and dims.y <= 248.5 and dims.z <= 248.5)
        status = "PASS" if (non_manifold == 0 and shells == 1 and vol > 0 and fits) else "WARN"
        print(f"  {obj.name:<30} | {dims.x:6.1f} x {dims.y:6.1f} x {dims.z:5.1f} mm | nm:{non_manifold} | shells:{shells} | vol: {vol/1000:6.1f} cm³ | {status}")
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True); bpy.context.view_layer.objects.active = obj
        # 01B 格栅板 / 01C / 04A2 / 05A2 顶盖 / 06/07/08 前脸导出 STL 时自动临时旋转放平至最佳打印贴床姿态 (Z=0)!
        saved_loc = obj.location.copy()
        saved_rot = obj.rotation_euler.copy()
        if obj.name == "01B_Top_Braun_Grille":
            obj.location = Vector((0.0, 0.0, GRILLE_THICK / 2.0))
            obj.rotation_euler = (0.0, 0.0, 0.0)
            bpy.context.view_layer.update()
        elif obj.name in ("01C_Core_Front_Lid", "04A2_Left_Wing_Top_Lid", "05A2_Right_Wing_Top_Lid"):
            # V5.20 三联纯平顶盖 (04A2 / 01C / 05A2): 自动旋转 Rx(-9.5°) 将纯平底面贴床 Z=0, 顶面水平 0 台阶纹 + 100% 零支撑!
            obj.rotation_euler = (-math.radians(TILT_DEG), 0.0, 0.0)
            obj.location = Vector((0.0, 0.0, 0.0))
            bpy.context.view_layer.update()
            world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
            min_x = min(v.x for v in world_verts)
            min_y = min(v.y for v in world_verts)
            min_z = min(v.z for v in world_verts)
            obj.location = Vector((-min_x, -min_y, -min_z))
            bpy.context.view_layer.update()
        elif obj.name == "05C_PD_Clamp":
            # 05C 微型压条自动翻转 Rx(180°) 将纯平顶面贴床 Z=0、0.65mm 压垫朝正上方 +Z, 100% 零支撑!
            obj.rotation_euler = (math.pi, 0.0, 0.0)
            obj.location = Vector((0.0, 0.0, 0.0))
            bpy.context.view_layer.update()
            world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
            min_x = min(v.x for v in world_verts)
            min_y = min(v.y for v in world_verts)
            min_z = min(v.z for v in world_verts)
            obj.location = Vector((-min_x, -min_y, -min_z))
            bpy.context.view_layer.update()
        elif obj.name in ("06_Front_Left_Corner", "07_Front_Center_Bar", "08_Front_Right_Console"):
            # Rx(+135°): 使 45° 前面板法线 (0,-1/√2,+1/√2) 精准转至 (0,0,-1) 紧贴 Z=0 PEI 热床, 零阶梯纹免支撑!
            obj.rotation_euler = (3.0 * math.pi / 4.0, 0.0, 0.0)
            obj.location = Vector((0.0, 0.0, 0.0))
            bpy.context.view_layer.update()
            world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
            min_x = min(v.x for v in world_verts)
            min_y = min(v.y for v in world_verts)
            min_z = min(v.z for v in world_verts)
            obj.location = Vector((-min_x, -min_y, -min_z))
            bpy.context.view_layer.update()
        elif obj.name == "12_Filter_Mesh_Insert":
            # 12 滤网片自动移至 Z=0.0..1.0 mm 贴床平放 (211.2 × 211.2 × 1.0 mm, 0 支撑!)
            obj.rotation_euler = (0.0, 0.0, 0.0)
            obj.location = Vector((0.0, 0.0, 0.0))
            bpy.context.view_layer.update()
            world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
            min_x = min(v.x for v in world_verts)
            min_y = min(v.y for v in world_verts)
            min_z = min(v.z for v in world_verts)
            obj.location = Vector((-min_x, -min_y, -min_z))
            bpy.context.view_layer.update()
        elif obj.name in ("10_EC11_Braun_Knob", "10_EC11_Braun_Knob_Orange_Inlay"):
            # 旋钮本体与博朗橙齐平嵌块在共享局部坐标系下正立放平至 Z=0 (本体 0..18mm, 嵌块 17.20..18.00mm), 双选拖入拓竹自动精确对齐!
            obj.location = Vector((0.0, 0.0, 0.0))
            obj.rotation_euler = (0.0, 0.0, 0.0)
            bpy.context.view_layer.update()
        bpy.ops.wm.stl_export(filepath=os.path.join(STL_DIR, f"{obj.name}.stl"),
                              export_selected_objects=True, global_scale=1.0, use_scene_unit=False, apply_modifiers=True)
        export_heatset_modifier_for_obj(obj, tmp_col)
        if obj.name in ("01B_Top_Braun_Grille", "01C_Core_Front_Lid", "04A2_Left_Wing_Top_Lid", "05A2_Right_Wing_Top_Lid", "05C_PD_Clamp", "06_Front_Left_Corner", "07_Front_Center_Bar", "08_Front_Right_Console", "10_EC11_Braun_Knob", "10_EC11_Braun_Knob_Orange_Inlay", "12_Filter_Mesh_Insert"):
            obj.location = saved_loc
            obj.rotation_euler = saved_rot
            bpy.context.view_layer.update()

    # 09 白色 95A TPU 排盘 STL (4 颗脚垫 + 2 颗 33.2×5.3×3.8mm 挡板内嵌缓冲垫[圆角面朝上0支撑!] + 1 颗过线塞)
    def make_flat_tpu_pad(x0, y0):
        bm_p = bm_box(x0, x0 + 33.2, y0, y0 + 5.3, 0.0, 3.8)
        top_e = [e for e in bm_p.edges if all(abs(v.co.z - 3.8) < 0.01 for v in e.verts)]
        bmesh.ops.bevel(bm_p, geom=top_e, offset=0.4, segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm_p, faces=bm_p.faces)
        return bm_p

    tpu_plate = [
        bm_box(0, 23.4, 0, 23.4, 0, 7.2),
        bm_box(30, 53.4, 0, 23.4, 0, 7.2),
        bm_box(60, 83.4, 0, 23.4, 0, 7.2),
        bm_box(90, 113.4, 0, 23.4, 0, 7.2),
        make_flat_tpu_pad(0.0, 34.0),
        make_flat_tpu_pad(40.0, 34.0),
        bm_box(82.0, 99.4, 34.0, 41.9, 0.0, 4.0),
    ]
    export_compact_plate_stl("09_TPU_Feet_and_Stops", tpu_plate, os.path.join(STL_DIR, "09_TPU_Feet_and_Stops.stl"), tmp_col)

    # 11 透明浅蓝 PETG 前挡板双件排盘 STL (前平面 -Y 贴床 Z=0, 内侧白TPU凹槽朝正上方 +Z, 100% 零支撑!)
    stop_obj_src = bpy.data.objects.get("11_Front_Stoppers_PETG")
    if stop_obj_src is not None:
        # 复刻单件局部坐标 (0..39.4, 0..5.4, 0..12.0), Rx(+90°) 放平至 X:[0..39.4], Y:[0..12.0], Z:[0..5.4], 凹槽朝上!
        bm_one = bm_box(0.0, 39.4, 0.0, 5.4, 0.0, 12.0)
        te = [e for e in bm_one.edges if all(abs(v.co.z - 12.0) < 0.01 for v in e.verts)]
        bmesh.ops.bevel(bm_one, geom=te, offset=0.8, segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm_one, faces=bm_one.faces)
        tmp_s = create_mesh_obj("_tmp_stop_one", bm_one, tmp_col)
        apply_bool(tmp_s, bm_box(3.0, 36.4, 2.4, 6.5, 5.0, 10.5), 'DIFFERENCE', tmp_col)
        bm_flat1 = bmesh.new(); bm_flat1.from_mesh(tmp_s.data)
        bmesh.ops.transform(bm_flat1, matrix=Matrix.Translation((0.0, 12.0, 0.0)) @ Matrix.Rotation(math.pi / 2.0, 4, 'X'), verts=bm_flat1.verts)
        bmesh.ops.recalc_face_normals(bm_flat1, faces=bm_flat1.faces)
        bm_flat2 = bm_flat1.copy()
        bmesh.ops.transform(bm_flat2, matrix=Matrix.Translation((46.0, 0.0, 0.0)), verts=bm_flat2.verts)
        me_ts = tmp_s.data
        bpy.data.objects.remove(tmp_s, do_unlink=True); bpy.data.meshes.remove(me_ts, do_unlink=True)
        export_compact_plate_stl("11_Front_Stoppers_PETG", [bm_flat1, bm_flat2], os.path.join(STL_DIR, "11_Front_Stoppers_PETG.stl"), tmp_col)
    print("=============================================================================\n")


# ==============================================================================
# 10. 博朗博物馆级棚拍灯光 + 视口自动聚焦校准 + 多角度渲染
# ==============================================================================
def configure_all_viewports():
    """确保用户打开 .blend 瞬间居中看到完整 Braun 大师版机身 (MEMORY 铁律!)"""
    col_s = bpy.data.collections.get('04_Studio_Setup')
    if col_s:
        for o in col_s.objects:
            if o.name != 'StudioCam':
                o.hide_viewport = True
    center = Vector((X_CENTER, 148.0, 48.0))
    eye = Vector((610.0, -350.0, 340.0))
    rot_q = (center - eye).to_track_quat('-Z', 'Y')
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == 'VIEW_3D':
                sp = area.spaces.active
                sp.clip_start = 1.0
                sp.clip_end = 25000.0
                sp.shading.type = 'SOLID'
                sp.shading.color_type = 'MATERIAL'
                sp.shading.show_cavity = True
                sp.shading.show_object_outline = True
                r3d = sp.region_3d
                r3d.view_perspective = 'PERSP'
                r3d.view_location = center
                r3d.view_distance = 680.0
                r3d.view_rotation = rot_q


def setup_studio(col_studio):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 800
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    scene.view_settings.exposure = 0.0

    # Dieter Rams 经典德系极简影棚 (暖中灰柔光画廊风, 极度衬托暖灰白+冰川透明浅蓝+白TPU+博朗橙!)
    world = bpy.data.worlds.new("BraunGalleryWorld")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.142, 0.148, 1.0)
        bg.inputs[1].default_value = 0.55

    # 柔灰石板桌面 (让透明浅蓝 PETG 的折光层次清晰可见!)
    floor_mat = make_pbr_mat("Gallery_Slate_Desk", (0.15, 0.155, 0.165), metallic=0.02, roughness=0.46)
    create_mesh_obj("Studio_Desk_Floor", bm_box(-600, 1000, -600, 1000, -4.0, 0.0), col_studio, floor_mat)

    def add_area_light(name, loc, target, energy, sx, sy, col=(1,1,1)):
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy; ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        link_obj(lo, col_studio)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        lo.visible_camera = False

    add_area_light("Key_Light", (560, -300, 500), (X_CENTER, 150, 52), 2800000, 420, 300, (1.0, 0.985, 0.96))
    add_area_light("Fill_Light", (-280, -200, 360), (X_CENTER, 150, 52), 1200000, 460, 340, (0.92, 0.95, 1.0))
    add_area_light("Rim_Light", (X_CENTER, 660, 400), (X_CENTER, 150, 55), 2200000, 540, 200, (1.0, 0.97, 0.92))
    add_area_light("Side_Ice_Rim", (660, 120, 120), (330, 150, 26), 1400000, 380, 180, (0.95, 0.98, 1.0))

    cd = bpy.data.cameras.new("StudioCam")
    cd.lens = 50.0; cd.clip_start = 1.0; cd.clip_end = 5000.0
    cam = bpy.data.objects.new("StudioCam", cd)
    link_obj(cam, col_studio)
    scene.camera = cam
    return cam


def render_view(cam, loc, target, lens, filepath):
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.render.filepath = filepath
    bpy.ops.render.render(write_still=True)


# ==============================================================================
# 8B. 原生 3D 工程尺寸标注层 (05_Dimensions_CAD — 免插件、打开即见、大纲一键开关、0影响STL!)
# ==============================================================================
def _bm_segment_bar(p0, p1, thickness=1.0):
    v = p1 - p0
    L = v.length
    if L < 1e-4:
        return bmesh.new()
    mid = (p0 + p1) * 0.5
    q = v.normalized().to_track_quat('X', 'Z')
    bm = bm_box(-L / 2.0, L / 2.0, -thickness / 2.0, thickness / 2.0, -thickness / 2.0, thickness / 2.0)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(mid) @ q.to_matrix().to_4x4(), verts=bm.verts)
    return bm


def _bm_arrow(tip, dir_vec, plane_normal, length=5.0, width=2.8, thick=1.0):
    d = dir_vec.normalized()
    n = plane_normal.normalized()
    s = n.cross(d).normalized()
    base = tip - d * length
    p_l = base + s * (width / 2.0)
    p_r = base - s * (width / 2.0)
    h = n * (thick / 2.0)
    bm = bmesh.new()
    v_top = [bm.verts.new(tip + h), bm.verts.new(p_l + h), bm.verts.new(p_r + h)]
    v_bot = [bm.verts.new(tip - h), bm.verts.new(p_l - h), bm.verts.new(p_r - h)]
    bm.faces.new(v_top)
    bm.faces.new(list(reversed(v_bot)))
    for i in range(3):
        j = (i + 1) % 3
        bm.faces.new([v_top[i], v_bot[i], v_bot[j], v_top[j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def add_cad_dim(name, p0, p1, offset_vec, label, col, mat, plane_normal=(0, 0, 1),
                text_rot=(0, 0, 0), text_size=11.0, text_shift=None, bar_t=1.0):
    p0 = Vector(p0); p1 = Vector(p1); off = Vector(offset_vec)
    n = Vector(plane_normal).normalized()
    a = p0 + off
    b = p1 + off
    off_dir = off.normalized() if off.length > 1e-4 else Vector((0, 1, 0))
    d_dir = (b - a).normalized()

    parts = []
    # 两条尺寸界线 (留2mm起点间隙, 外伸4mm)
    if off.length > 4.0:
        parts.append(_bm_segment_bar(p0 + off_dir * 2.0, a + off_dir * 4.0, bar_t * 0.75))
        parts.append(_bm_segment_bar(p1 + off_dir * 2.0, b + off_dir * 4.0, bar_t * 0.75))
    # 尺寸主线 + 双向箭头
    parts.append(_bm_segment_bar(a, b, bar_t))
    parts.append(_bm_arrow(a, -d_dir, n, length=5.2, width=3.0, thick=bar_t))
    parts.append(_bm_arrow(b, d_dir, n, length=5.2, width=3.0, thick=bar_t))

    create_mesh_obj(f"DIM_Line_{name}", merge_bms(parts), col, mat)

    # 3D 工程数值文字
    tc = bpy.data.curves.new(name=f"DIM_Txt_{name}", type='FONT')
    tc.body = label
    tc.align_x = 'CENTER'
    tc.align_y = 'CENTER'
    tc.size = text_size
    tc.extrude = 0.35
    to = bpy.data.objects.new(f"DIM_Txt_{name}", tc)
    link_obj(to, col)
    shift = Vector(text_shift) if text_shift is not None else (off_dir * (text_size * 0.78))
    to.location = (a + b) * 0.5 + shift
    to.rotation_euler = text_rot
    to.data.materials.append(mat)
    return to


def build_cad_dimensions(col, mats):
    """构建完整、清晰、无重叠的 3D CAD 工程尺寸标注层 (含俯视全尺寸 + 侧视高度/倾角)"""
    m_main = mats["cad_dim"]
    m_sub = mats["cad_dim_sub"]
    z_plan = 104.0  # 统一浮于整机最高点(96.8mm)上方 7.2mm, 正俯视与3D视角均无遮挡!

    # 1) 整机总宽 420.0 mm & 三段镜像对称宽 86.0 / 248.0 / 86.0 (位于后缘外侧)
    add_cad_dim("Total_W", (X0, Y_TOTAL, z_plan), (X3, Y_TOTAL, z_plan), (0, 48, 0),
                "420.0 mm (TOTAL W)", col, m_main, text_size=13.0, text_shift=(0, 10, 0), bar_t=1.2)
    add_cad_dim("Wing_L_W", (X0, Y_TOTAL, z_plan), (X1, Y_TOTAL, z_plan), (0, 20, 0),
                "86.0", col, m_main, text_size=11.0, text_shift=(0, 8.5, 0))
    add_cad_dim("Core_W", (X1, Y_TOTAL, z_plan), (X2, Y_TOTAL, z_plan), (0, 20, 0),
                "248.0 (01A1 / 02 CORE)", col, m_main, text_size=11.5, text_shift=(0, 8.5, 0))
    add_cad_dim("Wing_R_W", (X2, Y_TOTAL, z_plan), (X3, Y_TOTAL, z_plan), (0, 20, 0),
                "86.0", col, m_main, text_size=11.0, text_shift=(0, 8.5, 0))

    # 2) 整机总深 296.0 mm & 前后分段 52.0 / 244.0 (位于左侧外缘)
    rot_y = (0, 0, math.pi / 2.0)
    add_cad_dim("Total_D", (X0, 0, z_plan), (X0, Y_TOTAL, z_plan), (-52, 0, 0),
                "296.0 mm (TOTAL D)", col, m_main, text_rot=rot_y, text_size=13.0, text_shift=(-11, 0, 0), bar_t=1.2)
    add_cad_dim("Front_D", (X0, 0, z_plan), (X0, Y_FRONT, z_plan), (-22, 0, 0),
                "52.0", col, m_main, text_rot=rot_y, text_size=10.5, text_shift=(-9, 0, 0))
    add_cad_dim("Main_D", (X0, Y_FRONT, z_plan), (X0, Y_TOTAL, z_plan), (-22, 0, 0),
                "244.0 (MAIN)", col, m_main, text_rot=rot_y, text_size=11.0, text_shift=(-9, 0, 0))

    # 3) 超宽对称记忆海绵框 356.0 × 178.0 mm + 左右对称边距 32.0 mm
    add_cad_dim("Foam_W", (SEAL_X0, SEAL_Y0, z_plan), (SEAL_X1, SEAL_Y0, z_plan), (0, -24, 0),
                "356.0 (FOAM SEAL W)", col, m_sub, text_size=11.0, text_shift=(0, -9, 0))
    add_cad_dim("Foam_Margin_L", (X0, SEAL_Y0, z_plan), (SEAL_X0, SEAL_Y0, z_plan), (0, -24, 0),
                "32.0", col, m_sub, text_size=9.5, text_shift=(0, -9, 0))
    add_cad_dim("Foam_Margin_R", (SEAL_X1, SEAL_Y0, z_plan), (X3, SEAL_Y0, z_plan), (0, -24, 0),
                "32.0", col, m_sub, text_size=9.5, text_shift=(0, -9, 0))
    add_cad_dim("Foam_D", (SEAL_X1, SEAL_Y0, z_plan), (SEAL_X1, SEAL_Y1, z_plan), (54, 0, 0),
                "178.0 (FOAM D)", col, m_sub, text_rot=rot_y, text_size=11.0, text_shift=(10, 0, 0))

    # 4) V5.3 双 B12E 风扇腔净空 243.0 × 122.0 mm (放宽PETG收缩公差!) & 前抽屉宽 220.0 mm
    add_cad_dim("Fan_Cavity_W", (X1 + WALL, 144.0, z_plan), (X2 - WALL, 144.0, z_plan), (0, -84, 0),
                "243.0 (FAN CAVITY W | 2x120)", col, m_sub, text_size=10.5, text_shift=(0, -9, 0))
    add_cad_dim("Fan_Cavity_D", (X2 - WALL, 144.0, z_plan), (X2 - WALL, 266.0, z_plan), (150, 0, 0),
                "122.0 (FAN D)", col, m_sub, text_rot=rot_y, text_size=10.5, text_shift=(10, 0, 0))
    add_cad_dim("Drawer_W", (DRAWER_X0, 0, z_plan), (DRAWER_X1, 0, z_plan), (0, -26, 0),
                "220.0 (DUST DRAWER W)", col, m_main, text_size=11.0, text_shift=(0, -9, 0))

    # 5) 侧视高度与倾角标注 (竖立在右侧 X=432, 3D 旋转查看高度与9.5°倾角一目了然!)
    rot_yz = (math.pi / 2.0, 0, math.pi / 2.0)
    add_cad_dim("Front_H", (X3, Y_SLOPE_END, 0.0), (X3, Y_SLOPE_END, Z_FRONT_TOP), (18, 0, 0),
                "54.0", col, m_main, plane_normal=(1, 0, 0), text_rot=rot_yz, text_size=10.0, text_shift=(0, -14, 0))
    add_cad_dim("Rear_H", (X3, Y_TOTAL, 0.0), (X3, Y_TOTAL, z_top(Y_TOTAL)), (18, 0, 0),
                "96.8", col, m_main, plane_normal=(1, 0, 0), text_rot=rot_yz, text_size=10.0, text_shift=(0, 14, 0))
    add_cad_dim("Split_Z", (X3, 100.0, 0.0), (X3, 100.0, Z_SPLIT), (18, 0, 0),
                "Z=35.0 | 9.5°", col, m_sub, plane_normal=(1, 0, 0), text_rot=rot_yz, text_size=9.5, text_shift=(0, 22, 0))


def main():
    clear_scene()
    col_petg = make_collection("01_Printable_PETG")
    col_tpu = make_collection("02_Printable_TPU")
    col_hw = make_collection("03_Hardware_Reference_Visual")
    col_studio = make_collection("04_Studio_Setup")
    col_dim = make_collection("05_Dimensions_CAD")

    mats = create_materials()

    p01a1, p01b, p01c = build_core_upper_plenum(col_petg, mats)
    p02 = build_core_lower_base(col_petg, mats)
    p03 = build_dust_filter_drawer(col_petg, mats)
    p04a1, p04a2, p04b = build_left_wing(col_petg, mats)
    p05a1, p05a2, p05b, p05c = build_right_elec_wing(col_petg, mats)
    p06, p07, p08 = build_front_modules(col_petg, mats)
    p09 = build_tpu_parts(col_tpu, mats)
    p10, p10_inlay = build_ec11_knob(col_petg, mats)
    p11 = build_front_stoppers_petg(col_petg, mats)
    p12 = build_filter_mesh_insert(col_petg, mats)

    build_hardware_visuals(col_hw, mats)
    build_cad_dimensions(col_dim, mats)

    printable_objs = [p01a1, p01b, p01c, p02, p03, p04a1, p04a2, p04b, p05a1, p05a2, p05b, p05c, p06, p07, p08, p09, p10, p10_inlay, p11, p12]
    audit_and_export_stls(printable_objs, col_studio)
    export_knob_dualcolor_3mf(p10, p10_inlay, os.path.join(STL_DIR, "10_EC11_Braun_Knob_AMS_DualColor.3mf"))

    cam = setup_studio(col_studio)
    configure_all_viewports()

    blend_path = os.path.join(OUT_DIR, "legion_pressure_cooler.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    if os.environ.get("SKIP_RENDER") == "1":
        print("SKIP_RENDER=1 set. V5.22 Type-C PD 12V Trigger Edition Blend & 20 STLs + 3MF saved.")
        return

    # 1) 隐藏尺寸层 -> 渲染主视角、前控特写、外侧倒角特写、后背 Type-C PD 视角!
    for o in col_dim.objects:
        o.hide_render = True
    render_view(cam, (565, -350, 250), (X_CENTER, 130, 46), 48.0, os.path.join(RENDER_DIR, "01_hero_front_right.png"))
    render_view(cam, (430, -140, 128), (377, 22, 34), 68.0, os.path.join(RENDER_DIR, "02_console_closeup.png"))
    render_view(cam, (610, 190, 115), (415, 175, 58), 62.0, os.path.join(RENDER_DIR, "17_side_chamfer_closeup.png"))
    render_view(cam, (485, 535, 165), (355, 290, 48), 55.0, os.path.join(RENDER_DIR, "03_rear_dc099_view.png"))

    # 2) 右翼 V5.22 四合一扩展母板 + CH224K Type-C PD 诱骗器装机图 (14_right_wing_modular_layout.png)
    keep_rw = {"05B_Right_Elec_Wing_Bottom", "05C_PD_Clamp", "HW_Carrier_PCB_66x90", "HW_MINI560_5V_Buck",
               "HW_ESP32_S3_DevKitC1", "HW_ESP32_S3_Module", "HW_Cap_470uF_25V",
               "HW_Cap_470uF_10V", "HW_U_LVL_DIP14", "HW_CH224K_PD_Module", "HW_CH224K_TypeC_Shell"}
    for cname in ("01_Printable_PETG", "02_Printable_TPU", "03_Hardware_Reference_Visual"):
        for o in bpy.data.collections[cname].objects:
            o.hide_render = (o.name not in keep_rw)
    render_view(cam, (550, 20, 225), (378, 215, 44), 50.0, os.path.join(RENDER_DIR, "14_right_wing_modular_layout.png"))

    # 3) 01A1 ↔ 05A1 扩宽 18.0 × 8.5 mm 双PWM+双ARGB高位过线口验收图 (16_cable_passthrough_18x8_5.png)
    for cname in ("01_Printable_PETG", "02_Printable_TPU", "03_Hardware_Reference_Visual"):
        for o in bpy.data.collections[cname].objects:
            o.hide_render = (o.name != "01A1_Core_Fan_Housing")
    render_view(cam, (490, 110, 145), (334, 245, 68), 55.0, os.path.join(RENDER_DIR, "16_cable_passthrough_18x8_5.png"))

    print("V5.20 DIETER RAMS TRIPLE-FLAT-LID ZERO-SUPPORT EDITION ALL DONE!")


if __name__ == "__main__":
    main()
