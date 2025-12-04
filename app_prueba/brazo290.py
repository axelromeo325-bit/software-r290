import serial
import serial.tools.list_ports
import time
import threading
import tkinter as tk
from tkinter import ttk
import threading
import re

DEBUG = True

ser = None

dark_mode = False


# ---------------------------------------
#  Estado de la "tarea" local
# ---------------------------------------
task_index = 0
task_total = 0


#
current_F = 0
current_T = 0
pending_F = None  # valor esperado localmente tras presionar aumentar/disminuir
pending_T = None  # valor esperado localmente para T (tiempo)

# ---------------------------------------
#  FUNCIÓN PARA ENVIAR COMANDOS
# ---------------------------------------
def send(cmd):
    global last_command_sent
    last_command_sent = cmd
    if ser is None:
        if DEBUG: print("[WARN] No conectado")
        return ""

    full = cmd + "\r\n"
    if DEBUG:
        print(f"[DEBUG] SEND -> {cmd}")

    try:
        ser.write(full.encode())
        time.sleep(0.01)
        resp = ser.read_all().decode(errors="ignore")

        if DEBUG:
            print(f"[DEBUG] RECV <- {repr(resp)}")
        return resp
    except Exception as e:
        if DEBUG: print("[ERROR] Serial send:", e)
        return ""


def apply_theme(mode: str):
    """Apply theme colors to main widgets. Mode is 'light' or 'dark'."""
    
    light = {
        'bg': '#ECEFF1',
        'panel_bg': 'white',
        'text': '#37474F',
        'button_bg': '#FF5252',
        'button_fg': 'white',
        'entry_bg': 'white',
        'entry_fg': '#37474F'
    }
    dark = {
        'bg': "#141414",
        'panel_bg': "#1A1919",
        'text': '#ECEFF1',
        'button_bg': '#d32f2f',
        'button_fg': '#263238',
        'entry_bg': "#252B2E",
        'entry_fg': '#ECEFF1'
    }
    colors = dark if mode == 'dark' else light

    try:
        root.configure(bg=colors['bg'])
    except Exception:
        pass

    
    try:
        style.configure('Card.TFrame', background=colors['panel_bg'])
        style.configure('TButton', background=colors['button_bg'], foreground=colors['button_fg'])
    except Exception:
        pass

    
    def _update_widget(widget):
        for w in widget.winfo_children():
            cls = w.winfo_class()
            try:
                if cls in ('Frame', 'LabelFrame'):
                    w.config(bg=colors['panel_bg'])
                elif cls == 'Label':
                    w.config(bg=colors['panel_bg'], fg=colors['text'])
                elif cls == 'Button':
                    try:
                        cur_bg = w.cget('bg') or ''
                    except Exception:
                        cur_bg = ''
                    preserve_colors = { '#4caf50', '#d32f2f', '#ff5252'}
                    # Si el botón es de eje (incremento/decremento), preserva color
                    btn_text = getattr(w, 'cget', lambda x: None)('text') if hasattr(w, 'cget') else None
                    if btn_text in ('+', '-') and cur_bg.lower() in preserve_colors:
                        pass  # No sobrescribir color personalizado
                    elif cur_bg.lower() not in preserve_colors:
                        w.config(bg=colors['button_bg'], fg=colors['button_fg'])
                elif cls == 'Entry':
                    w.config(bg=colors['entry_bg'], fg=colors['entry_fg'])
                elif cls == 'Scale':
                    
                    pass
            except Exception:
                pass
            _update_widget(w)

    
    try:
        for panel in (top_panel, left_panel, right_panel, vt_panel, pos_panel, content_holder, bottom_frame, sl_frame, control_frame):
            try:
                panel.config(bg=colors['panel_bg'])
            except Exception:
                pass
            _update_widget(panel)
    except Exception:
        pass


def toggle_theme():
    global dark_mode
    dark_mode = not dark_mode
    apply_theme('dark' if dark_mode else 'light')


# ---------------------------------------
#  COMANDOS DEL BRAZO
# ---------------------------------------
def home_all():
    send("$H")
    reset_sliders()

import threading
import time   

def next_move():
   global task_index
   task_index += 1
   send("$NEXT")
   update_task_label()

def add_move():
    global task_total
    send("$ADD")
    task_total += 1
    update_task_label()

def save_task():
    send("$SAVE1")
    update_task_label()

def open_task():
    global task_total, task_index        # DESACTIVAR sincronización
    resp = send("$LIST1")
    matches = re.findall(r"@<L\d+/\d+/(\d+)/V\d+>", resp)
    if matches:
        task_total = int(matches[0])
    else:
        task_total = 0
    task_index = 0
    update_task_label()

def run_task():
    global task_index
    send("$RUN")
    if task_total > 0:
        task_index = 1
    else:
        task_index = 0
    update_task_label()

def clear_task():
    global task_index, task_total
    send("$CLEAR")
    task_index = 0
    task_total = 0
    update_task_label()

def parse_task_info(texto):
    if not texto:
        return None, None
    m = re.search(r"<L\d+/(\d+)/(\d+)/V\d+>", texto)
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))

# MOVIMIENTO
def move_x(v): send(f"X{v}")
def move_y(v): send(f"Y{v}")
def move_z(v): send(f"Z{v}")

# SUCCIÓN
def succionar_on(): send("M18")
def succionar_off(): send("M19")

# CAMBIO DE MODO
def change_mode():
    """Incrementa `control_val` en +1 cada vez que se oprime el botón
    y actualiza la visibilidad de los sliders según la nueva paridad."""
    global control_val, show_sliders, sl_frame, control_frame, suction_frame
    try:
        control_val = int(control_val)
    except Exception:
        control_val = 0

    control_val += 1
    # recalcular visibilidad: mostrar sliders cuando control_val es par
    show_sliders = (control_val % 2 == 0)

    # Actualizar GUI: mostrar/ocultar `sl_frame` y la etiqueta alternativa
    try:
        if show_sliders:
            # ocultar control_frame y mostrar sliders (empaquetar antes de suction_frame)
            try:
                if control_frame and control_frame.winfo_ismapped():
                    control_frame.pack_forget()
            except Exception:
                pass
            if not sl_frame.winfo_ismapped():
                try:
                    sl_frame.pack()
                except Exception:
                    sl_frame.pack()
        else:
            # ocultar sliders y mostrar control_frame (empaquetar antes de suction_frame)
            try:
                if sl_frame and sl_frame.winfo_ismapped():
                    sl_frame.pack_forget()
            except Exception:
                pass
            # Si aún no se crearon las filas de control, crearlas ahora
            try:
                if not control_entries:
                    _make_control_row("X")
                    _make_control_row("Y")
                    _make_control_row("Z")
            except Exception:
                pass

            if control_frame and not control_frame.winfo_ismapped():
                try:
                    control_frame.pack(pady=20)
                except Exception:
                    control_frame.pack(pady=20)
    except Exception:
        # si algo falla en la manipulación de widgets, no romper la app
        pass

    if DEBUG:
        print(f"[DEBUG] change_mode pressed -> control_val={control_val}")

# LECTURA GENERAL
def get_positions(): return send("@<VV2.1.b>")

# COMANDOS DE TUS VARIABLES F Y T
def add_speed():
    global current_F, pending_F, current_T
    try:
        current_F = int(current_F)
    except Exception:
        current_F = 0
    current_F += 100
    pending_F = current_F
    # Actualiza la etiqueta inmediatamente
    try:
        lbl_FT.config(text=f"F={current_F}   T={current_T}")
    except Exception:
        pass
    # Enviar comando al dispositivo (no bloquear la UI con la respuesta)
    threading.Thread(target=lambda: send("$SPEED+1"), daemon=True).start()
def rest_speed():
    global current_F, pending_F, current_T
    try:
        current_F = int(current_F)
    except Exception:
        current_F = 0
    current_F -= 100
    if current_F < 0:
        current_F = 0
    pending_F = current_F
    try:
        lbl_FT.config(text=f"F={current_F}   T={current_T}")
    except Exception:
        pass
    threading.Thread(target=lambda: send("$SPEED-1"), daemon=True).start()

def add_time():
    global current_T, pending_T, current_F
    try:
        current_T = int(current_T)
    except Exception:
        current_T = 0
    current_T += 100
    pending_T = current_T
    try:
        lbl_FT.config(text=f"F={current_F}   T={current_T}")
    except Exception:
        pass
    threading.Thread(target=lambda: send("$TIME+10"), daemon=True).start()


def rest_time():
    global current_T, pending_T, current_F
    try:
        current_T = int(current_T)
    except Exception:
        current_T = 0
    current_T -= 100
    if current_T < 0:
        current_T = 0
    pending_T = current_T
    try:
        lbl_FT.config(text=f"F={current_F}   T={current_T}")
    except Exception:
        pass
    threading.Thread(target=lambda: send("$TIME-10"), daemon=True).start()

# ---------------------------------------
#  PARSE DE XYZ
# ---------------------------------------
current_pos = {"X": "0", "Y": "0", "Z": "0"}

def parse_positions(texto):
    if not texto:
        return None, None, None

    num = r"([+-]?\d+(?:\.\d+)?)"
    xm = re.search(rf"X\s*=?\s*{num}", texto)
    ym = re.search(rf"Y\s*=?\s*{num}", texto)
    zm = re.search(rf"Z\s*=?\s*{num}", texto)

    return (xm.group(1) if xm else None,
            ym.group(1) if ym else None,
            zm.group(1) if zm else None)

# ---------------------------------------
#  PARSE DE F Y T
# ---------------------------------------
def parse_FT(texto):
    # ejemplo recibido: <F02000/T3200>
    m = re.search(r"<F(\d+)/T(\d+)>", texto)
    if not m:
        return None, None
    return m.group(1), m.group(2)

# ---------------------------------------
#  GUI
# ---------------------------------------
root = tk.Tk()
root.title("Control de Brazo Robótico 290")
root.geometry("650x650+0+0")
root.configure(bg="#ECEFF1")
root.resizable(False, False)

style = ttk.Style()
style.theme_use("clam")

style.configure("Card.TFrame",
                background="white",
                relief="raised",
                borderwidth=2)

# NOTE: TButton style configured here was removed because most buttons are tk.Button
# and the style was not consistently applied across platforms.

# ---------------------------------------
#  PANEL SUPERIOR – SELECCIÓN DE PUERTO
# ---------------------------------------
top_panel = ttk.Frame(root, style="Card.TFrame")
top_panel.place(x=15, y=15, width=620, height=70)

tk.Label(top_panel, text="Conexión Serial",
         bg="white", font=("Segoe UI", 14, "bold")).place(x=18, y=5)

ports = [p.device for p in serial.tools.list_ports.comports()]
port_var = tk.StringVar(value="Selecciona un puerto")

port_menu = ttk.Combobox(top_panel, values=ports, textvariable=port_var,
                         state="readonly", width=25)
port_menu.place(x=20, y=35)

lbl_con_status = tk.Label(top_panel, text="No conectado",
                          bg="white", fg="red",
                          font=("Segoe UI", 11))
lbl_con_status.place(x=260, y=25)

def conectar():
    global ser
    p = port_var.get()
    if isinstance(p, str) and p.startswith("COM"):
        try:
            ser = serial.Serial(p, 115200, timeout=0.1)
            time.sleep(2)
            lbl_con_status.config(text=f"Conectado a {p}", fg="green")
        except Exception as e:
            lbl_con_status.config(text=f"Error al conectar", fg="red")
            if DEBUG: print("Error conectar:", e)
    else:
        lbl_con_status.config(text="Selecciona un puerto válido", fg="red")

btn_conectar = tk.Button(top_panel, text="Conectar",
                         bg="#4CAF50", fg="white",
                         font=("Segoe UI", 11),
                         command=conectar)
btn_conectar.place(x=450, y=20)

#
btn_toggle_theme = tk.Button(top_panel, text="Tema",
                             bg="#757575", fg="white",
                             font=("Segoe UI", 10),
                             command=toggle_theme)
btn_toggle_theme.place(x=560, y=22.5)

# ---------------------------------------
#  PANEL IZQUIERDO – ACCIONES
# ---------------------------------------
left_panel = ttk.Frame(root, style="Card.TFrame")
left_panel.place(x=15, y=100, width=200, height=380)

tk.Label(left_panel, text="Acciones",
         font=("Segoe UI", 14, "bold"),
         bg="white").pack(pady=8)

tk.Button(left_panel, text="🏠 Home", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=home_all).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="📂 Abrir tarea", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=open_task).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="🗑 Limpiar tarea", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=clear_task).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="➡ Siguiente acción", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=next_move).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="➕ Agregar mov.", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=add_move).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="💾 Guardar acción", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=save_task).pack(fill="x", padx=15, pady=4)
tk.Button(left_panel, text="▶ Ejecutar tarea", bg="#FF5252", fg="white",
          font=("Segoe UI", 10), command=run_task).pack(fill="x", padx=15, pady=4)

lbl_task_step = tk.Label(left_panel, text="Paso: 0 / 0",
                         font=("Segoe UI", 11, "bold"),
                         bg="white", fg="#37474F")
lbl_task_step.pack(pady=10)

def update_task_label():
    lbl_task_step.config(text=f"Paso: {task_index} / {task_total}")

# ---------------------------------------
#  PANEL DERECHA – SLIDERS + SUCCIÓN + F/T
# ---------------------------------------

control_val = globals().get("control", 0)
try:
    control_val = int(control_val)
except Exception:
    control_val = 0

#
show_sliders = (control_val % 2 == 0)

right_panel = ttk.Frame(root, style="Card.TFrame")
right_panel.place(x=230, y=100, width=405, height=380)

tk.Label(right_panel, text="Controles",
         bg="white", font=("Segoe UI", 14, "bold")).pack(pady=10)

content_holder = tk.Frame(right_panel, bg="white")
content_holder.place(x=10, y=35, width=385, height=260)

sl_frame = tk.Frame(content_holder, bg="white")
control_frame = tk.Frame(content_holder, bg="white")
control_entries = {}

def _make_control_row(axis):
    row = tk.Frame(control_frame, bg="white")
    row.pack(pady=2, padx=8, fill="x")

    tk.Label(row, text=f"  Eje {axis}", bg="white", font=("Segoe UI", 12, "bold")).pack(side="top", padx=(0,10),)
    # Contenedor derecho para los controles: organizados con grid
    ctrl = tk.Frame(row, bg="white")
    ctrl.pack(side="right")

    
    entry = tk.Entry(ctrl, width=6, justify="center", font=("Segoe UI", 10))
    entry.insert(0, "1")
    entry.grid(row=0, column=1, padx=6,)
    control_entries[axis] = entry

    
    btn_dec = tk.Button(ctrl, text="-", bg="#FF5252", fg="white",
                        font=("Segoe UI", 11, "bold"), width=5,
                        command=lambda a=axis: adjust_axis(a, -1))
    btn_dec.grid(row=0, column=0)

    
    btn_inc = tk.Button(ctrl, text="+", bg="#4CAF50", fg="white",
                        font=("Segoe UI", 11, "bold"), width=5,
                        command=lambda a=axis: adjust_axis(a, 1))
    btn_inc.grid(row=0, column=2)

 
if show_sliders:
    sl_frame.pack(fill="both", expand=True)
else:
    # crear controles en orden X, Y, Z (primero X)
    _make_control_row("X")
    _make_control_row("Y")
    _make_control_row("Z")
    control_frame.pack(fill="both", expand=True)

sliders = {}

def make_slider(axis):
    frame = ttk.Frame(sl_frame, style="Card.TFrame")
    frame.pack(pady=10, padx=10, fill="x")

    tk.Label(frame, text=f"Eje {axis}",
             bg="white", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=8, pady=(6, 0))

    slider = ttk.Scale(frame, from_=0, to=50, orient="horizontal",
                       length=300,
                       command=lambda v, a=axis: (move_x(v) if a == "X"
                                                 else move_y(v) if a == "Y"
                                                 else move_z(v)))
    slider.pack(pady=6, padx=8, fill="x")
    sliders[axis] = slider

for ax in ["X", "Y", "Z"]:
    make_slider(ax)

def reset_sliders():
    for s in sliders.values():
        s.set(0)

def adjust_axis(axis, sign):
    """Ajusta la posición del eje `axis` sumando o restando el valor
    contenido en el entry correspondiente. `sign` debe ser +1 o -1."""
    global current_pos, sliders
    try:
        ent = control_entries.get(axis)
        if ent is None:
            return
        val_text = ent.get().strip()
        if not val_text:
            return
        delta = float(val_text)
        if sign not in (1, -1):
            return

        # obtener posición actual (float)
        cur = 0.0
        try:
            cur = float(current_pos.get(axis, "0") or 0)
        except Exception:
            cur = 0.0

        new = cur + sign * delta

        # Evitar valores negativos: si ya está en 0 y se intenta restar, no hacer nada.
        if sign == -1 and cur <= 0:
            if DEBUG: print(f"[DEBUG] adjust_axis: intento de restar por debajo de 0 en eje {axis}; operación ignorada")
            return

        # Si la operación llevaría a negativo, recortar a 0
        if new < 0:
            new = 0

        # enviar comando absoluto para mover al nuevo valor
        if axis == "X":
            move_x(new)
        elif axis == "Y":
            move_y(new)
        elif axis == "Z":
            move_z(new)

        # actualizar estado local y GUI
        current_pos[axis] = str(new)
        try:
            # actualizar label de posiciones
            root.after(0, lambda: lbl_pos.config(text=f"X={current_pos['X']}   Y={current_pos['Y']}   Z={current_pos['Z']}"))
            # si hay sliders visibles, actualizar su valor
            if axis in sliders:
                root.after(0, lambda a=axis, v=new: sliders[a].set(float(v)))
        except Exception:
            pass
    except Exception:
        if DEBUG: print(f"[DEBUG] adjust_axis error for {axis}")

# ---- SUCCIÓN y CONTROLES INFERIORES (fijos) ----
# Bottom frame fijo para que su posición no cambie cuando cambiamos el contenido superior
bottom_frame = tk.Frame(right_panel, bg="white")
bottom_frame.place(x=10, y=280, width=385, height=90)

suction_frame = tk.Frame(bottom_frame, bg="white")
suction_frame.pack(fill="x")

btn_suc_on = tk.Button(suction_frame, text="🧲 Succionar ON",
                       bg="#4CAF50", fg="white", font=("Segoe UI", 11),
                       command=succionar_on)
btn_suc_on.grid(row=0, column=0, padx=20, pady=4, sticky="ew")

btn_suc_off = tk.Button(suction_frame, text="🧲 Succionar OFF",
                        bg="#D32F2F", fg="white", font=("Segoe UI", 11),
                        command=succionar_off)
btn_suc_off.grid(row=0, column=1, padx=20, pady=4, sticky="ew")

suction_frame.grid_columnconfigure(0, weight=1)
suction_frame.grid_columnconfigure(1, weight=1)

btn_change_mode = tk.Button(bottom_frame, text="Cambiar Modo",
                            bg="#FF5252", fg="white", font=("Segoe UI", 11), command=change_mode)
btn_change_mode.pack(pady=4)

# ---------------------------------------
#  PANEL VELOCIDAD / TIEMPO  (REHECHO)
# ---------------------------------------
vt_panel = ttk.Frame(root, style="Card.TFrame")
vt_panel.place(x=15, y=495, width=620, height=75)

# Label FT único
lbl_FT = tk.Label(vt_panel,
                  text="F=0   T=0",
                  bg="white",
                  font=("Segoe UI", 12, "bold"))
lbl_FT.pack(pady=2)

# Frame interno
vt_buttons = tk.Frame(vt_panel, bg="white")
vt_buttons.pack(fill="x", pady=2, padx=20)

# ---- Botones velocidad ----
btn_speed_dec = tk.Button(vt_buttons, text="➖ Velocidad",
                          bg="#D32F2F", fg="white",
                          font=("Segoe UI", 10),
                          command=rest_speed)
btn_speed_dec.grid(row=0, column=0, padx=10, pady=2, sticky="ew")

btn_speed_inc = tk.Button(vt_buttons, text="➕ Velocidad",
                          bg="#4CAF50", fg="white",
                          font=("Segoe UI", 10),
                          command=add_speed)
btn_speed_inc.grid(row=0, column=1, padx=10, pady=2, sticky="ew")

# ---- Botones tiempo ----
btn_time_dec = tk.Button(vt_buttons, text="➖ Tiempo",
                         bg="#D32F2F", fg="white",
                         font=("Segoe UI", 10),
                         command=rest_time)
btn_time_dec.grid(row=0, column=2, padx=10, pady=2, sticky="ew")

btn_time_inc = tk.Button(vt_buttons, text="➕ Tiempo",
                         bg="#4CAF50", fg="white",
                         font=("Segoe UI", 10),
                         command=add_time)
btn_time_inc.grid(row=0, column=3, padx=10, pady=2, sticky="ew")

for i in range(4):
    vt_buttons.grid_columnconfigure(i, weight=1)

# ---------------------------------------
#  PANEL INFERIOR – XYZ 
# ---------------------------------------
pos_panel = ttk.Frame(root, style="Card.TFrame")
pos_panel.place(x=15, y=585, width=620, height=55)

lbl_pos = tk.Label(pos_panel,
                   text="X=0   Y=0   Z=0",
                   bg="white",
                   font=("Segoe UI", 14))
lbl_pos.pack(pady=10)

# ---------------------------------------
#  HILO DE MONITOREO
# ---------------------------------------
def update_positions():
    global current_pos, task_index, task_total
    global current_F, current_T, last_command_sent, pending_F, pending_T

    while True:
        if ser is not None:

            resp = get_positions()

            # POSICIONES XYZ
            x, y, z = parse_positions(resp)
            if x: current_pos["X"] = x
            if y: current_pos["Y"] = y
            if z: current_pos["Z"] = z

            # PASO DE LA TAREA
            paso, total = parse_task_info(resp)
            if paso is not None:
                task_index = paso
            if total is not None:
                task_total = total

            # F / T
            F, T = parse_FT(resp)
            if F:
                try:
                    f_val = int(F)
                except Exception:
                    f_val = 0
                # Si se envió un comando y estamos esperando un valor, solo sincronizar
                # si el dispositivo reporta un valor distinto
                if pending_F is not None:
                    if f_val != pending_F:
                        current_F = f_val  # dispositivo tiene otro valor: actualizar UI
                    # En cualquier caso, limpiamos pending_F porque el dispositivo respondió
                    pending_F = None
                else:
                    current_F = f_val
            if T:
                try:
                    t_val = int(T)
                except Exception:
                    t_val = 0
                if pending_T is not None:
                    if t_val != pending_T:
                        current_T = t_val
                    pending_T = None
                else:
                    current_T = t_val

            
            root.after(0, lambda:
                lbl_pos.config(text=f"X={current_pos['X']}   "
                                    f"Y={current_pos['Y']}   "
                                    f"Z={current_pos['Z']}"))

            root.after(0, lambda:
                lbl_FT.config(text=f"F={current_F}   T={current_T}"))

            root.after(0, update_task_label)
        time.sleep(0.25)

threading.Thread(target=update_positions, daemon=True).start()

#
update_task_label()

# Aplicar tema inicial
apply_theme('dark' if dark_mode else 'light')

root.mainloop()
