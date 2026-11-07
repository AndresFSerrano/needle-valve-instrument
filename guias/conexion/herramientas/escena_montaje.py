import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SALIDA = ARGS[0] if ARGS else os.path.join(AQUI, "render")
MUESTRAS = int(ARGS[1]) if len(ARGS) > 1 else 128
ESCALA = int(ARGS[2]) if len(ARGS) > 2 else 100
TEXTURA = os.path.join(AQUI, "textura_protoboard.png")
os.makedirs(SALIDA, exist_ok=True)

PASO = 2.54
TOPE = 9.5
FILAS = {"a": -13.97, "b": -11.43, "c": -8.89, "d": -6.35, "e": -3.81, "f": 3.81, "g": 6.35, "h": 8.89, "i": 11.43, "j": 13.97}
RIELES = {("abajo", "+"): -22.24, ("abajo", "-"): -19.7, ("arriba", "-"): 19.7, ("arriba", "+"): 22.24}

ARD_X, ARD_Y = -65.0, -71.0
PCB_Z = 2.0
PCB_TOPE = PCB_Z + 1.6
HEADER_TOPE = PCB_TOPE + 8.5
PINES_ARD = {"5V": (1.4, -24.1), "GND": (1.5, -24.1), "A0": (1.9, -24.1), "A1": (2.0, -24.1), "2": (2.4, 24.1), "3": (2.3, 24.1)}

TUBO_Y, TUBO_Z = -62.0, 45.0
X_SENSOR = 35.0
YF_X, YF_Z = 100.0, 10.0

bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene
MATERIALES = {}


def lineal(hexcolor):
    valores = []
    for i in (1, 3, 5):
        c = int(hexcolor[i:i + 2], 16) / 255
        valores.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (valores[0], valores[1], valores[2], 1.0)


def entrada(nodo, *nombres):
    for nombre in nombres:
        if nombre in nodo.inputs:
            return nodo.inputs[nombre]
    return None


def material(hexcolor, rugosidad=0.5, metal=0.0, transmision=0.0, emision=0.0):
    clave = (hexcolor, rugosidad, metal, transmision, emision)
    if clave in MATERIALES:
        return MATERIALES[clave]
    m = bpy.data.materials.new("m%d" % len(MATERIALES))
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = lineal(hexcolor)
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metal
    if transmision:
        entrada(bsdf, "Transmission Weight", "Transmission").default_value = transmision
        bsdf.inputs["IOR"].default_value = 1.45
    if emision:
        entrada(bsdf, "Emission Color", "Emission").default_value = lineal(hexcolor)
        bsdf.inputs["Emission Strength"].default_value = emision
    MATERIALES[clave] = m
    return m


def asignar(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def caja(centro, dims, mat, nombre="caja"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = dims
    return asignar(obj, mat)


def cilindro(centro, radio, largo, mat, eje="z", vertices=32):
    rot = {"z": (0, 0, 0), "x": (0, math.pi / 2, 0), "y": (math.pi / 2, 0, 0)}[eje]
    bpy.ops.mesh.primitive_cylinder_add(radius=radio, depth=largo, location=centro, rotation=rot, vertices=vertices)
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    return asignar(obj, mat)


def esfera(centro, radio, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radio, location=centro, segments=32, ring_count=16)
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    return asignar(obj, mat)


def texto(cuerpo, centro, tam, mat, rot_z=0.0):
    curva = bpy.data.curves.new("t", "FONT")
    curva.body = cuerpo
    curva.size = tam
    curva.align_x = "CENTER"
    curva.align_y = "CENTER"
    obj = bpy.data.objects.new("t", curva)
    escena.collection.objects.link(obj)
    obj.location = centro
    obj.rotation_euler = (0, 0, rot_z)
    obj.data.materials.append(mat)
    return obj


def segmento(a, b, radio, mat):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radio, depth=d.length, location=(a + b) / 2, vertices=12)
    obj = bpy.context.active_object
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("Z", "Y")
    return asignar(obj, mat)


def columna(u):
    return (u - 32) * PASO


def hueco(nombre):
    return (columna(int(nombre[1:])), FILAS[nombre[0]])


def riel(lado, signo, u):
    return (columna(u), RIELES[(lado, signo)])


def pin_arduino(nombre):
    pulgadas, y_local = PINES_ARD[nombre]
    return (ARD_X + pulgadas * 25.4 - 34.29, ARD_Y + y_local)


NEGRO = material("#151515", 0.45)
PLATA = material("#c8c8c8", 0.25, 1.0)
BLANCO_TEXTO = material("#ffffff", 0.5, emision=0.6)

caja((0, 0, 0), (2000, 2000, 0.01), material("#e7e4de", 0.85), "mesa")

caja((0, 0, TOPE / 2), (175, 65, TOPE), material("#ecebe5", 0.6), "protoboard")
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, TOPE + 0.02))
plano = bpy.context.active_object
plano.scale = (175, 65, 1)
mat_tex = bpy.data.materials.new("textura")
mat_tex.use_nodes = True
nodos = mat_tex.node_tree.nodes
imagen = nodos.new("ShaderNodeTexImage")
imagen.image = bpy.data.images.load(TEXTURA)
imagen.interpolation = "Cubic"
bsdf = nodos["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.6
mat_tex.node_tree.links.new(imagen.outputs["Color"], bsdf.inputs["Base Color"])
asignar(plano, mat_tex)

caja((ARD_X, ARD_Y, PCB_Z + 0.8), (68.6, 53.3, 1.6), material("#00878f", 0.45), "arduino")
for dx, dy in ((-30, -22), (-30, 22), (30, -22), (30, 22)):
    cilindro((ARD_X + dx, ARD_Y + dy, PCB_Z / 2), 1.5, PCB_Z, NEGRO)
caja((ARD_X - 32.3, ARD_Y + 11.4, PCB_TOPE + 5.5), (16, 12, 11), PLATA, "usb")
caja((ARD_X - 33.3, ARD_Y - 18.6, PCB_TOPE + 5.5), (14, 9, 11), NEGRO, "jack")
caja((ARD_X + 12, ARD_Y - 6, PCB_TOPE + 0.75), (37, 9.5, 1.5), material("#2a2a2a", 0.6))
caja((ARD_X + 12, ARD_Y - 6, PCB_TOPE + 3.2), (35, 7.5, 3.5), NEGRO, "atmega")
caja((ARD_X - 26, ARD_Y + 24, PCB_TOPE + 1.5), (6, 6, 3), PLATA, "reset")
for inicio, n, y_local in ((1.0, 8, -24.1), (1.9, 6, -24.1), (0.9, 10, 24.1), (1.9, 8, 24.1)):
    largo = n * PASO
    x_centro = ARD_X + (inicio + (n - 1) * 0.05) * 25.4 - 34.29
    caja((x_centro, ARD_Y + y_local, PCB_TOPE + 4.25), (largo, 2.54, 8.5), NEGRO, "header")
mat_pcb_txt = BLANCO_TEXTO
for nombre in PINES_ARD:
    x, y = pin_arduino(nombre)
    dy = 4.2 if y < ARD_Y else -4.2
    texto("~3" if nombre == "3" else nombre, (x, y + dy, PCB_TOPE + 0.02), 2.0, mat_pcb_txt)
texto("POWER", (ARD_X + 1.35 * 25.4 - 34.29, ARD_Y - 15.5, PCB_TOPE + 0.02), 1.6, mat_pcb_txt)
texto("ANALOG IN", (ARD_X + 2.15 * 25.4 - 34.29, ARD_Y - 15.5, PCB_TOPE + 0.02), 1.6, mat_pcb_txt)
texto("DIGITAL (PWM~)", (ARD_X + 2.1 * 25.4 - 34.29, ARD_Y + 15.5, PCB_TOPE + 0.02), 1.6, mat_pcb_txt)
texto("UNO", (ARD_X + 8, ARD_Y + 6, PCB_TOPE + 0.02), 6.0, mat_pcb_txt)
texto("ARDUINO", (ARD_X - 12, ARD_Y + 6, PCB_TOPE + 0.02), 2.6, mat_pcb_txt)

xs_chip = [columna(u) for u in range(20, 24)]
x_chip = sum(xs_chip) / 4
for x in xs_chip:
    for signo in (-1, 1):
        caja((x, signo * 3.81, TOPE + 1.3), (0.5, 0.3, 2.6), PLATA)
        caja((x, signo * 3.5, TOPE + 2.5), (0.5, 0.9, 0.3), PLATA)
caja((x_chip, 0, TOPE + 2.65), (10.0, 6.35, 3.3), NEGRO, "lm358")
cilindro((x_chip - 5.0, 0, TOPE + 4.31), 0.9, 0.04, material("#555555", 0.6))
cilindro((xs_chip[0] + 0.4, -2.0, TOPE + 4.31), 0.45, 0.04, material("#555555", 0.6))
texto("LM358", (x_chip + 0.6, 0.5, TOPE + 4.32), 1.5, BLANCO_TEXTO)

x_trim = columna(13)
caja((x_trim, -2.6, TOPE + 5.5), (9.6, 4.8, 10), material("#2c63c9", 0.35), "trimmer")
cilindro((x_trim + 3.3, -2.6, TOPE + 10.7), 1.15, 1.4, material("#c9a227", 0.3, 1.0))
texto("203", (x_trim - 1.5, -5.03, TOPE + 6), 1.6, BLANCO_TEXTO).rotation_euler = (math.pi / 2, 0, 0)

COLORES_RES = {"rojo": "#c00000", "cafe": "#6b3e10", "negro": "#111111", "naranja": "#f08c00", "dorado": "#c9a227"}


def resistencia(a, b, bandas):
    z = TOPE + 2.6
    a3 = Vector((a[0], a[1], z))
    b3 = Vector((b[0], b[1], z))
    segmento((a[0], a[1], TOPE - 1), a3, 0.25, PLATA)
    segmento((b[0], b[1], TOPE - 1), b3, 0.25, PLATA)
    segmento(a3, b3, 0.25, PLATA)
    eje = (b3 - a3).normalized()
    centro = (a3 + b3) / 2
    cuerpo = segmento(centro - eje * 3.0, centro + eje * 3.0, 1.15, material("#e3cf9e", 0.5))
    bpy.ops.object.shade_smooth()
    for frac, nombre in zip((-2.0, -1.0, 0.0, 2.0), bandas):
        segmento(centro + eje * (frac - 0.3), centro + eje * (frac + 0.3), 1.2, material(COLORES_RES[nombre], 0.4))
    return centro


centro_10k = resistencia(hueco("b22"), riel("abajo", "-", 22), ("cafe", "negro", "naranja", "dorado"))
centro_220 = resistencia(riel("arriba", "+", 28), hueco("j28"), ("rojo", "rojo", "cafe", "dorado"))

vidrio = material("#cfe6f7", 0.08, transmision=0.92)
cilindro((35, TUBO_Y, TUBO_Z), 4.75, 50, vidrio, eje="x")
cilindro((X_SENSOR, TUBO_Y, TUBO_Z), 4.9, 12, NEGRO, eje="x")
cilindro((7, TUBO_Y, TUBO_Z), 3.0, 14, material("#f4f4f0", 0.3, transmision=0.6), eje="x")
for x in (16, 54):
    caja((x, TUBO_Y, 20.1), (6, 12, 40.2), material("#9a9a9a", 0.6))

LED_IR = material("#dfe6ff", 0.1, transmision=0.7)
esfera((X_SENSOR, TUBO_Y, TUBO_Z + 7.35), 2.5, LED_IR)
cilindro((X_SENSOR, TUBO_Y, TUBO_Z + 9.7), 2.5, 4.7, LED_IR)
cilindro((X_SENSOR, TUBO_Y, TUBO_Z + 12.55), 2.9, 1.0, LED_IR)
LED_LARGA = (X_SENSOR - 1.27, TUBO_Y, TUBO_Z + 13.05 + 17)
LED_CORTA = (X_SENSOR + 1.27, TUBO_Y, TUBO_Z + 13.05 + 14)
for punta in (LED_LARGA, LED_CORTA):
    segmento((punta[0], punta[1], TUBO_Z + 13.05), punta, 0.25, PLATA)
REC = material("#141414", 0.15)
esfera((X_SENSOR, TUBO_Y, TUBO_Z - 7.35), 2.5, REC)
cilindro((X_SENSOR, TUBO_Y, TUBO_Z - 9.7), 2.5, 4.7, REC)
cilindro((X_SENSOR, TUBO_Y, TUBO_Z - 12.55), 2.9, 1.0, REC)
REC_LARGA = (X_SENSOR - 1.27, TUBO_Y, TUBO_Z - 13.05 - 17)
REC_CORTA = (X_SENSOR + 1.27, TUBO_Y, TUBO_Z - 13.05 - 14)
for punta in (REC_LARGA, REC_CORTA):
    segmento((punta[0], punta[1], TUBO_Z - 13.05), punta, 0.25, PLATA)

curva = bpy.data.curves.new("manguera", "CURVE")
curva.dimensions = "3D"
curva.bevel_depth = 4.75
curva.bevel_resolution = 6
sp = curva.splines.new("BEZIER")
sp.bezier_points.add(1)
p0, p1 = sp.bezier_points
for p in (p0, p1):
    p.handle_left_type = p.handle_right_type = "FREE"
p0.co = (60, TUBO_Y, TUBO_Z)
p0.handle_left = (55, TUBO_Y, TUBO_Z)
p0.handle_right = (75, TUBO_Y, TUBO_Z)
p1.co = (82, TUBO_Y, YF_Z)
p1.handle_left = (67, TUBO_Y, YF_Z)
p1.handle_right = (88, TUBO_Y, YF_Z)
manguera = bpy.data.objects.new("manguera", curva)
escena.collection.objects.link(manguera)
manguera.data.materials.append(vidrio)

caja((YF_X, TUBO_Y, YF_Z), (24, 16, 15), material("#1c1c1c", 0.5), "yf")
cilindro((YF_X, TUBO_Y, YF_Z + 8.6), 6.5, 2.2, material("#2a2a2a", 0.4))
cilindro((YF_X - 16.5, TUBO_Y, YF_Z), 3.5, 9, material("#1c1c1c", 0.5), eje="x")
cilindro((YF_X + 16.5, TUBO_Y, YF_Z), 3.5, 9, material("#1c1c1c", 0.5), eje="x")
texto("YF-S401", (YF_X, TUBO_Y - 3.5, YF_Z + 9.75), 2.6, BLANCO_TEXTO)
texto("→", (YF_X, TUBO_Y + 3.5, YF_Z + 9.75), 4.0, BLANCO_TEXTO)

COLOR_CABLE = {
    "rojo": "#d62728", "negro": "#232323", "cian": "#17becf", "verde": "#2ca02c", "azul": "#1f77b4",
    "amarillo": "#e0b000", "naranja": "#ff7f0e", "morado": "#9467bd", "cafe": "#8c564b",
}


CABLES = bpy.data.collections.new("cables")
escena.collection.children.link(CABLES)


def a_cables(obj):
    for col in list(obj.users_collection):
        col.objects.unlink(obj)
    CABLES.objects.link(obj)
    return obj


def macho_en(xy, z_base):
    a_cables(caja((xy[0], xy[1], z_base + 7), (2.5, 2.5, 14), NEGRO))
    return Vector((xy[0], xy[1], z_base + 14))


def hembra_arriba(punta):
    a_cables(caja((punta[0], punta[1], punta[2] + 4), (2.5, 2.5, 14), NEGRO))
    return Vector((punta[0], punta[1], punta[2] + 11))


def hembra_abajo(punta):
    a_cables(caja((punta[0], punta[1], punta[2] - 4), (2.5, 2.5, 14), NEGRO))
    return Vector((punta[0], punta[1], punta[2] - 11))


def cable(a, da, b, db, color):
    curva = bpy.data.curves.new("cable", "CURVE")
    curva.dimensions = "3D"
    curva.bevel_depth = 0.65
    curva.bevel_resolution = 3
    curva.resolution_u = 32
    sp = curva.splines.new("BEZIER")
    sp.bezier_points.add(1)
    p0, p1 = sp.bezier_points
    for p in (p0, p1):
        p.handle_left_type = p.handle_right_type = "FREE"
    a, b, da, db = Vector(a), Vector(b), Vector(da), Vector(db)
    p0.co = a
    p0.handle_right = a + da
    p0.handle_left = a - da
    p1.co = b
    p1.handle_left = b + db
    p1.handle_right = b - db
    obj = bpy.data.objects.new("cable", curva)
    CABLES.objects.link(obj)
    obj.data.materials.append(material(COLOR_CABLE[color], 0.4))


def alto(a, b):
    return 6 + 0.32 * (Vector(a) - Vector(b)).length


EXTREMOS = {}


def lugar(nombre):
    if nombre[0] in "+-":
        lado = "abajo" if "abajo" in nombre else "arriba"
        return riel(lado, nombre[0], int(nombre.split(lado)[1])), ("riel +" if nombre[0] == "+" else "riel −")
    return hueco(nombre), nombre


def puente(numero, a_nombre, b_nombre, color):
    xy_a, et_a = lugar(a_nombre)
    xy_b, et_b = lugar(b_nombre)
    a = macho_en(xy_a, TOPE)
    b = macho_en(xy_b, TOPE)
    h = alto(a, b)
    cable(a, (0, 0, h), b, (0, 0, h), color)
    EXTREMOS[numero] = [(list(a), "placa", et_a), (list(b), "placa", et_b)]


def al_arduino(numero, a_nombre, pin, color):
    xy_a, et_a = lugar(a_nombre)
    a = macho_en(xy_a, TOPE)
    b = macho_en(pin_arduino(pin), HEADER_TOPE)
    h = alto(a, b)
    cable(a, (0, 0, h), b, (0, 0, h), color)
    EXTREMOS[numero] = [(list(a), "placa", et_a), (list(b), "arduino", pin if pin[0] in "AG5" else "pin " + pin)]


def al_tubo(numero, a_nombre, punta, arriba, color, h_a, h_b):
    xy_a, et_a = lugar(a_nombre)
    a = macho_en(xy_a, TOPE)
    b = hembra_arriba(punta) if arriba else hembra_abajo(punta)
    cable(a, (0, 0, h_a), b, (0, 0, h_b), color)
    return a, b, et_a


al_arduino(1, "+abajo3", "5V", "rojo")
al_arduino(2, "-abajo4", "GND", "negro")
puente(3, "+abajo1", "+arriba1", "rojo")
puente(4, "-abajo2", "-arriba2", "negro")
puente(5, "j20", "+arriba20", "rojo")
puente(6, "a23", "-abajo23", "negro")
puente(7, "a12", "-abajo11", "negro")
puente(8, "a14", "+abajo14", "rojo")
puente(9, "b13", "b21", "naranja")
al_arduino(10, "a13", "A1", "verde")
al_arduino(11, "c22", "A0", "cian")
for numero, a_nombre, punta, arriba, color, h_a, h_b, nombre in (
    (12, "d22", REC_LARGA, False, "cafe", 30, -4, "pata larga"),
    (13, "+abajo27", REC_CORTA, False, "rojo", 25, -4, "pata corta"),
    (15, "h28", LED_LARGA, True, "morado", 40, 25, "pata larga"),
    (16, "-arriba29", LED_CORTA, True, "negro", 40, 22, "pata corta"),
):
    a, b, et_a = al_tubo(numero, a_nombre, punta, arriba, color, h_a, h_b)
    EXTREMOS[numero] = [(list(a), "placa", et_a), (list(b), "tubo", nombre)]
al_arduino(14, "a20", "2", "azul")

for numero, x_cable, destino, color in ((17, YF_X - 4, "+abajo25", "rojo"), (18, YF_X, "-abajo26", "negro")):
    xy_b, et_b = lugar(destino)
    a = Vector((x_cable, TUBO_Y + 8, YF_Z + 2))
    b = macho_en(xy_b, TOPE)
    cable(a, (0, 40, 10), b, (0, 0, 30), color)
    EXTREMOS[numero] = [(list(a), "yf", color), (list(b), "placa", et_b)]
a = Vector((YF_X + 4, TUBO_Y + 8, YF_Z + 2))
b = macho_en(pin_arduino("3"), HEADER_TOPE)
cable(a, (0, 25, 15), b, (0, 0, 35), "amarillo")
EXTREMOS[19] = [(list(a), "yf", "amarillo"), (list(b), "arduino", "pin 3")]

COMPONENTES = {
    "A": (ARD_X + 12, ARD_Y - 6, PCB_TOPE + 5),
    "B": (40, 12, TOPE),
    "C": (x_chip, 0, TOPE + 4.3),
    "D": (x_trim, -2.6, TOPE + 10),
    "E": tuple(centro_10k),
    "F": tuple(centro_220),
    "G": (X_SENSOR, TUBO_Y, TUBO_Z + 12),
    "H": (X_SENSOR, TUBO_Y, TUBO_Z - 12),
    "I": (22, TUBO_Y, TUBO_Z + 4.75),
    "J": (YF_X, TUBO_Y, YF_Z + 7.5),
}

PATAS = []
for i, x in enumerate(xs_chip):
    salto = 2.6 if i % 2 == 0 else 5.4
    PATAS.append(((x, -3.81, TOPE), "%d → e%d" % (i + 1, 20 + i), (0, -salto)))
    PATAS.append(((x, 3.81, TOPE), "%d → f%d" % (8 - i, 20 + i), (0, salto)))
PATAS.append(((columna(12), -3.81, TOPE), "e12", (-0.6, -3.4)))
PATAS.append(((columna(13), -3.81, TOPE), "e13 · centro", (0, -6.2)))
PATAS.append(((columna(14), -3.81, TOPE), "e14", (0.6, -3.4)))
PATAS.append(((columna(22), FILAS["b"], TOPE), "b22", (3.2, 0)))
PATAS.append(((columna(22), RIELES[("abajo", "-")], TOPE), "riel −", (4.2, 0)))
PATAS.append(((columna(28), RIELES[("arriba", "+")], TOPE), "riel +", (4.2, 0)))
PATAS.append(((columna(28), FILAS["j"], TOPE), "j28", (3.2, 0)))
PATAS.append(((x_chip - 5.0, 0, TOPE + 4.3), "muesca", (-5.5, 0)))

bpy.ops.object.light_add(type="SUN", location=(0, 0, 300))
sol = bpy.context.active_object
sol.data.energy = 2.4
sol.data.angle = math.radians(30)
sol.rotation_euler = (math.radians(38), 0, math.radians(-28))
mundo = bpy.data.worlds.new("mundo")
escena.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.85, 0.86, 0.9, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.05

escena.render.engine = "CYCLES"
escena.cycles.device = "CPU"
escena.cycles.samples = MUESTRAS
escena.cycles.use_denoising = True
escena.view_settings.view_transform = "Standard"
escena.render.resolution_x = 1800
escena.render.resolution_y = 1200
escena.render.resolution_percentage = ESCALA

VISTAS = {
    "general": ((-2, -185, 285), (-2, -30, 8), 43),
    "protoboard": ((-44, 0, 300), (-44, 0.001, 0), 0),
    "piezas": ((-31, 0, 300), (-31, 0.001, 0), 0),
    "arduino": ((-56, -122, 178), (-55, -66, 5), 50),
    "tubo": ((72, -215, 150), (58, -52, 50), 40),
}

datos = {}
for nombre, (ubicacion, objetivo, lente) in VISTAS.items():
    datos_cam = bpy.data.cameras.new(nombre)
    datos_cam.lens = lente if lente else 50
    if not lente:
        datos_cam.type = "ORTHO"
        datos_cam.ortho_scale = 100 if nombre == "protoboard" else 72
    CABLES.hide_render = nombre == "piezas"
    datos_cam.clip_start = 1
    datos_cam.clip_end = 5000
    cam = bpy.data.objects.new(nombre, datos_cam)
    escena.collection.objects.link(cam)
    cam.location = ubicacion
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = (Vector(objetivo) - Vector(ubicacion)).to_track_quat("-Z", "Y")
    escena.camera = cam
    bpy.context.view_layer.update()
    ancho = escena.render.resolution_x * ESCALA // 100
    altura = escena.render.resolution_y * ESCALA // 100

    def proyectar(punto):
        co = world_to_camera_view(escena, cam, Vector(punto))
        return [co.x * ancho, (1 - co.y) * altura, co.z]

    datos[nombre] = {
        "tam": [ancho, altura],
        "cables": {str(n): [[proyectar(p), tipo, et] for p, tipo, et in extremos] for n, extremos in EXTREMOS.items()},
        "componentes": {letra: proyectar(p) for letra, p in COMPONENTES.items()},
        "patas": [[proyectar(p), proyectar((p[0] + d[0], p[1] + d[1], p[2])), et] for p, et, d in PATAS],
    }
    escena.render.filepath = os.path.join(SALIDA, nombre + ".png")
    bpy.ops.render.render(write_still=True)

with open(os.path.join(SALIDA, "anclas.json"), "w", encoding="utf-8") as f:
    json.dump(datos, f, indent=1)
print("listo", SALIDA)
