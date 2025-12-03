# enmoda_app.py
"""
ENMODA - Software de Gestión de Materias Primas y Producción (versión beta)
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import sqlite3
import datetime
import math
import os

DB_FILENAME = "enmoda.db"

# -------------------------
# BASE DE DATOS (SQLite)
# -------------------------
class Database:
    def __init__(self, filenombre=DB_FILENAME):
        self.conn = sqlite3.connect(filenombre)
        self.create_tables()

    def create_tables(self):
        c = self.conn.cursor()
        # Tabla inventario: materiales (tela en kilos, rendimiento en metros por kilo)
        c.execute('''
        CREATE TABLE IF NOT EXISTS inventario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            proveedor TEXT,
            fecha_compra TEXT,
            costo_unitario REAL DEFAULT 0,
            cantidad_kg REAL DEFAULT 0,
            metros_por_kg REAL DEFAULT 0,
            porcentaje_perdida REAL DEFAULT 0,
            notas TEXT
        )
        ''')
        # Tabla pedidos
        c.execute('''
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente TEXT NOT NULL,
            productoo TEXT NOT NULL,
            tamaño TEXT,
            cantidad INTEGER DEFAULT 1,
            tela_por_unidad_m REAL DEFAULT 0,
            estado TEXT DEFAULT '25%',
            fecha_creacion TEXT
        )
        ''')
        self.conn.commit()

    # INVENTARIO CRUD
    def add_inventario(self, nombre, proveedor, fecha_compra, costo_unitario,
                      cantidad_kg, metros_por_kg, porcentaje_perdida, notas):
        c = self.conn.cursor()
        c.execute('''
            INSERT INTO inventario (nombre, proveedor, fecha_compra, costo_unitario, cantidad_kg, metros_por_kg, porcentaje_perdida, notas)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (nombre, proveedor, fecha_compra, costo_unitario, cantidad_kg, metros_por_kg, porcentaje_perdida, notas))
        self.conn.commit()
        return c.lastrowid

    def update_inventario(self, id_, **kwargs):
        columns = []
        values = []
        for k, v in kwargs.items():
            columns.append(f"{k}=?")
            values.append(v)
        values.append(id_)
        sql = f"UPDATE inventario SET {', '.join(columns)} WHERE id=?"
        c = self.conn.cursor()
        c.execute(sql, values)
        self.conn.commit()

    def delete_inventario(self, id_):
        c = self.conn.cursor()
        c.execute("DELETE FROM inventario WHERE id=?", (id_,))
        self.conn.commit()

    def list_inventario(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM inventario ORDER BY nombre")
        return c.fetchall()

    def get_inventario(self, id_):
        c = self.conn.cursor()
        c.execute("SELECT * FROM inventario WHERE id=?", (id_,))
        return c.fetchone()

    # PEDIDOS CRUD
    def add_order(self, cliente, productoo, tamaño, cantidad, tela_por_unidad_m, estado):
        c = self.conn.cursor()
        created = datetime.datetime.now().isoformat()
        c.execute('''
            INSERT INTO pedidos (cliente, productoo, tamaño, cantidad, tela_por_unidad_m, estado, fecha_creacion)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (cliente, productoo, tamaño, cantidad, tela_por_unidad_m, estado, created))
        self.conn.commit()
        return c.lastrowid

    def update_order(self, id_, **kwargs):
        columns = []
        values = []
        for k, v in kwargs.items():
            columns.append(f"{k}=?")
            values.append(v)
        values.append(id_)
        sql = f"UPDATE pedidos SET {', '.join(columns)} WHERE id=?"
        c = self.conn.cursor()
        c.execute(sql, values)
        self.conn.commit()

    def delete_order(self, id_):
        c = self.conn.cursor()
        c.execute("DELETE FROM pedidos WHERE id=?", (id_,))
        self.conn.commit()

    def list_pedidos(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM pedidos ORDER BY fecha_creacion DESC")
        return c.fetchall()

    def get_order(self, id_):
        c = self.conn.cursor()
        c.execute("SELECT * FROM pedidos WHERE id=?", (id_,))
        return c.fetchone()

    # UTIL: sumar metros disponibles totales en inventario
    def total_metros_disponibles(self):
        c = self.conn.cursor()
        c.execute("SELECT cantidad_kg, metros_por_kg, porcentaje_perdida FROM inventario")
        total = 0.0
        for qkg, mkg, loss in c.fetchall():
            if qkg is None: qkg = 0
            if mkg is None: mkg = 0
            if loss is None: loss = 0
            meters = qkg * mkg * (1 - loss/100.0)
            total += meters
        return total

    # UTIL: valor total inventario
    def total_inventario_value(self):
        c = self.conn.cursor()
        c.execute("SELECT cantidad_kg, costo_unitario FROM inventario")
        total = 0.0
        for qkg, cost in c.fetchall():
            if qkg is None: qkg = 0
            if cost is None: cost = 0
            total += qkg * cost
        return total

# -------------------------
# UTILIDADES (cálculos)
# -------------------------
def compute_metros_disponibles(record):
    # record: as returned by DB inventario row
    # schema: (id, nombre, proveedor, fecha_compra, costo_unitario, cantidad_kg, metros_por_kg, porcentaje_perdida, notas)
    _, nombre, proveedor, fecha_compra, costo_unitario, qkg, mkg, porcentaje_perdida, notas = record
    qkg = qkg or 0.0
    mkg = mkg or 0.0
    porcentaje_perdida = porcentaje_perdida or 0.0
    meters = qkg * mkg * (1 - porcentaje_perdida/100.0)
    return meters

def garments_possible_from_inventario(total_meters, tela_por_unidad_m):
    if tela_por_unidad_m <= 0:
        return 0
    return int(math.floor(total_meters / tela_por_unidad_m))

# -------------------------
# INTERFAZ (Tkinter)
# -------------------------
class ENMODAApp(tk.Tk):
    def __init__(self):
        super().__init__()
        icon = tk.PhotoImage(file="ENMODA logo.png")
        self.iconphoto(True, icon)
        self.title("ENMODA - Gestión de Materias Primas y Producción")
        self.geometry("1000x650")
        self.resizable(True, True)
        self.db = Database(DB_FILENAME)

        # Top menu
        self.create_menu()
        # Main tabs
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self.inventario_frame = InventoryFrame(self.notebook, self.db)
        self.pedidos_frame = OrdersFrame(self.notebook, self.db)
        self.productooion_frame = ProductionFrame(self.notebook, self.db)
        self.reports_frame = ReportsFrame(self.notebook, self.db)

        self.notebook.add(self.inventario_frame, text="Inventario")
        self.notebook.add(self.pedidos_frame, text="Pedidos")
        self.notebook.add(self.productooion_frame, text="Producción")
        self.notebook.add(self.reports_frame, text="Reportes")

    def create_menu(self):
        menubar = tk.Menu(self)
        # Archivo
        filemenu = tk.Menu(menubar, tearoff=0)
        
        filemenu.add_separator()
        filemenu.add_command(label="Salir", command=self.quit)
        menubar.add_cascade(label="Archivo", menu=filemenu)

        helpmenu = tk.Menu(menubar, tearoff=0)
        helpmenu.add_command(label="Acerca de", command=self.show_about)
        menubar.add_cascade(label="Ayuda", menu=helpmenu)

        self.config(menu=menubar)

    def show_about(self):
        messagebox.showinfo("Acerca de", "ENMODA - Gestión de Materias Primas y Producción\nVersión: Completa\nAutor: Estudiante\n")
    

# -------------------------
# FRAME: INVENTARIO
# -------------------------
class InventoryFrame(ttk.Frame):
    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.db = db
        self.pack(fill="both", expand=True)
        # Top controls
        top = ttk.Frame(self)
        top.pack(side="top", fill="x", padx=6, pady=6)

        btn_add = ttk.Button(top, text="Agregar Material", command=self.add_inventario_dialog)
        btn_edit = ttk.Button(top, text="Editar Material", command=self.edit_selected)
        btn_delete = ttk.Button(top, text="Eliminar Material", command=self.delete_selected)
        btn_refresh = ttk.Button(top, text="Refrescar", command=self.refresh)
        

        btn_add.pack(side="left", padx=4)
        btn_edit.pack(side="left", padx=4)
        btn_delete.pack(side="left", padx=4)
        btn_refresh.pack(side="left", padx=4)
        

        # Treeview inventario
        cols = ("id", "nombre", "proveedor", "fecha_compra", "costo_unitario", "cantidad_kg", "metros_por_kg", "porcentaje_perdida", "metros_disponibles")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

        # Inicializar
        self.refresh()

    def refresh(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for row in self.db.list_inventario():
            meters = compute_metros_disponibles(row)
            # Mostrar con 2 decimales y asegurar que no hay None
            cost_display = f"{(row[4] or 0):.2f}"
            qty_display = f"{(row[5] or 0):.2f}"
            mperkg_display = f"{(row[6] or 0):.2f}"
            loss_display = f"{(row[7] or 0):.1f}%"
            meters_display = f"{meters:.2f}"
            self.tree.insert("", "end", values=(
                row[0],
                row[1],
                row[2] or "",
                row[3] or "",
                cost_display,
                qty_display,
                mperkg_display,
                loss_display,
                meters_display
            ))

    def add_inventario_dialog(self):
        d = InventoryDialog(self, None)
        self.wait_window(d)
        if d.result:
            try:
                self.db.add_inventario(**d.result)
                messagebox.showinfo("Inventario", "Material agregado")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona un material para editar")
            return
        item = self.tree.item(sel[0])
        id_ = item["values"][0]
        record = self.db.get_inventario(id_)
        d = InventoryDialog(self, record)
        self.wait_window(d)
        if d.result:
            try:
                self.db.update_inventario(id_, **d.result)
                messagebox.showinfo("Inventario", "Material actualizado")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona un material para eliminar")
            return
        item = self.tree.item(sel[0])
        id_ = item["values"][0]
        if messagebox.askyesno("Confirmar", "¿Eliminar material seleccionado?"):
            self.db.delete_inventario(id_)
            self.refresh()


class InventoryDialog(tk.Toplevel):
    def __init__(self, parent, record=None):
        super().__init__(parent)
        self.title("Agregar Material" if record is None else "Editar Material")
        self.geometry("480x420")
        self.resizable(False, False)
        self.result = None
        self.record = record

        # Campos
        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        labels = [
            ("Nombre:", "nombre"),
            ("Proveedor:", "proveedor"),
            ("Fecha compra (YYYY-MM-DD):", "fecha_compra"),
            ("Costo unitario (por kg):", "costo_unitario"),
            ("Cantidad (kg):", "cantidad_kg"),
            ("Metros por kg (rendimiento):", "metros_por_kg"),
            ("Pérdida (%) al usar:", "porcentaje_perdida"),
            ("Notas:", "notas")
        ]
        self.vars = {}
        for i, (lbl, key) in enumerate(labels):
            ttk.Label(frm, text=lbl).grid(row=i, column=0, sticky="w", pady=6)
            ent = ttk.Entry(frm)
            ent.grid(row=i, column=1, sticky="ew", pady=6)
            self.vars[key] = ent
            frm.columnconfigure(1, weight=1)

        # rellenar si record
        if record:
            # record schema: id,nombre,proveedor,fecha_compra,costo_unitario,cantidad_kg,metros_por_kg,porcentaje_perdida,notas
            _, nombre, proveedor, fecha_compra, costo_unitario, cantidad_kg, metros_por_kg, porcentaje_perdida, notas = record
            self.vars["nombre"].insert(0, nombre)
            if proveedor: self.vars["proveedor"].insert(0, proveedor)
            if fecha_compra: self.vars["fecha_compra"].insert(0, fecha_compra)
            if costo_unitario is not None: self.vars["costo_unitario"].insert(0, str(costo_unitario))
            if cantidad_kg is not None: self.vars["cantidad_kg"].insert(0, str(cantidad_kg))
            if metros_por_kg is not None: self.vars["metros_por_kg"].insert(0, str(metros_por_kg))
            if porcentaje_perdida is not None: self.vars["porcentaje_perdida"].insert(0, str(porcentaje_perdida))
            if notas: self.vars["notas"].insert(0, notas)

        btns = ttk.Frame(frm)
        btns.grid(row=len(labels), column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Guardar", command=self.on_save).pack(side="left", padx=6)
        ttk.Button(btns, text="Cancelar", command=self.destroy).pack(side="left", padx=6)

    def on_save(self):
        try:
            nombre = self.vars["nombre"].get().strip()
            if not nombre:
                messagebox.showwarning("Validación", "Nombre es obligatorio")
                return
            proveedor = self.vars["proveedor"].get().strip()
            fecha_compra = self.vars["fecha_compra"].get().strip() or None
            costo_unitario = float(self.vars["costo_unitario"].get() or 0)
            cantidad_kg = float(self.vars["cantidad_kg"].get() or 0)
            metros_por_kg = float(self.vars["metros_por_kg"].get() or 0)
            porcentaje_perdida = float(self.vars["porcentaje_perdida"].get() or 0)
            notas = self.vars["notas"].get().strip()
            self.result = {
                "nombre": nombre,
                "proveedor": proveedor,
                "fecha_compra": fecha_compra,
                "costo_unitario": costo_unitario,
                "cantidad_kg": cantidad_kg,
                "metros_por_kg": metros_por_kg,
                "porcentaje_perdida": porcentaje_perdida,
                "notas": notas
            }
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Revisa los datos: {e}")

# -------------------------
# FRAME: PEDIDOS
# -------------------------
class OrdersFrame(ttk.Frame):
    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.db = db
        self.pack(fill="both", expand=True)

        top = ttk.Frame(self)
        top.pack(side="top", fill="x", padx=6, pady=6)
        ttk.Button(top, text="Nuevo Pedido", command=self.add_order_dialog).pack(side="left", padx=4)
        ttk.Button(top, text="Editar Pedido", command=self.edit_selected).pack(side="left", padx=4)
        ttk.Button(top, text="Eliminar Pedido", command=self.delete_selected).pack(side="left", padx=4)
        ttk.Button(top, text="Actualizar Estado", command=self.update_estado_selected).pack(side="left", padx=4)
        ttk.Button(top, text="Refrescar", command=self.refresh).pack(side="left", padx=4)

        cols = ("id","cliente","productoo","tamaño","cantidad","tela_por_unidad_m","estado","fecha_creacion")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

        self.refresh()

    def refresh(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        for row in self.db.list_pedidos():
            # row: id, cliente, productoo, tamaño, cantidad, tela_por_unidad_m, estado, fecha_creacion
            self.tree.insert("", "end", values=(row[0], row[1], row[2], row[3] or "", row[4], f"{(row[5] or 0):.2f}", row[6], row[7] or ""))

    def add_order_dialog(self):
        d = OrderDialog(self, None)
        self.wait_window(d)
        if d.result:
            data = d.result
            try:
                self.db.add_order(data["cliente"], data["productoo"], data["tamaño"], int(data["cantidad"]), float(data["tela_por_unidad_m"]), data["estado"])
                messagebox.showinfo("Pedidos", "Pedido agregado")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona un pedido para editar")
            return
        id_ = self.tree.item(sel[0])["values"][0]
        record = self.db.get_order(id_)
        d = OrderDialog(self, record)
        self.wait_window(d)
        if d.result:
            data = d.result
            try:
                self.db.update_order(id_, cliente=data["cliente"], productoo=data["productoo"], tamaño=data["tamaño"], cantidad=int(data["cantidad"]), tela_por_unidad_m=float(data["tela_por_unidad_m"]), estado=data["estado"])
                messagebox.showinfo("Pedidos", "Pedido actualizado")
                self.refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona un pedido para eliminar")
            return
        id_ = self.tree.item(sel[0])["values"][0]
        if messagebox.askyesno("Confirmar", "¿Eliminar pedido?"):
            self.db.delete_order(id_)
            self.refresh()

    def update_estado_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona un pedido para actualizar estado")
            return
        id_ = self.tree.item(sel[0])["values"][0]
        curr = self.db.get_order(id_)
        estado_options = ["25%","50%","75%","100%"]
        new_estado = simpledialog.askstring("Actualizar estado", "Ingresa nuevo estado (25%,50%,75%,100%)", initialvalue=curr[6] if curr else "25%")
        if new_estado and new_estado in estado_options:
            self.db.update_order(id_, estado=new_estado)
            self.refresh()
        else:
            messagebox.showwarning("Estado inválido", "Usa uno de: 25%,50%,75%,100%")

class OrderDialog(tk.Toplevel):
    def __init__(self, parent, record=None):
        super().__init__(parent)
        self.title("Nuevo Pedido" if record is None else "Editar Pedido")
        self.geometry("420x330")
        self.resizable(False, False)
        self.result = None
        self.record = record

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill="both", expand=True)

        labels = [
            ("Cliente:", "cliente"),
            ("Producto (ej. camisa):", "productoo"),
            ("Talla:", "tamaño"),
            ("Cantidad (prendas):", "cantidad"),
            ("Tela por prenda (m):", "tela_por_unidad_m"),
            ("Estado (25%,50%,75%,100%):", "estado")
        ]
        self.vars = {}
        for i, (lbl, key) in enumerate(labels):
            ttk.Label(frm, text=lbl).grid(row=i, column=0, sticky="w", pady=6)
            ent = ttk.Entry(frm)
            ent.grid(row=i, column=1, sticky="ew", pady=6)
            self.vars[key] = ent
            frm.columnconfigure(1, weight=1)

        if record:
            # id, cliente, productoo, tamaño, cantidad, tela_por_unidad_m, estado, fecha_creacion
            _, cliente, productoo, tamaño, cantidad, fpm, estado, created = record
            self.vars["cliente"].insert(0, cliente)
            self.vars["productoo"].insert(0, productoo)
            if tamaño: self.vars["tamaño"].insert(0, tamaño)
            self.vars["cantidad"].insert(0, str(cantidad))
            self.vars["tela_por_unidad_m"].insert(0, str(fpm))
            self.vars["estado"].insert(0, estado)

        btns = ttk.Frame(frm)
        btns.grid(row=len(labels), column=0, columnspan=2, pady=12)
        ttk.Button(btns, text="Guardar", command=self.on_save).pack(side="left", padx=6)
        ttk.Button(btns, text="Cancelar", command=self.destroy).pack(side="left", padx=6)

    def on_save(self):
        try:
            cliente = self.vars["cliente"].get().strip()
            productoo = self.vars["productoo"].get().strip()
            tamaño = self.vars["tamaño"].get().strip()
            cantidad = int(self.vars["cantidad"].get() or 0)
            tela_por_unidad_m = float(self.vars["tela_por_unidad_m"].get() or 0)
            estado = self.vars["estado"].get().strip() or "25%"

            if not cliente or not productoo or cantidad <= 0 or tela_por_unidad_m <= 0:
                messagebox.showwarning("Validación", "Completa cliente, productooo, cantidad y tela por prenda")
                return

            self.result = {
                "cliente": cliente,
                "productoo": productoo,
                "tamaño": tamaño,
                "cantidad": cantidad,
                "tela_por_unidad_m": tela_por_unidad_m,
                "estado": estado
            }
            self.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Revisa los datos que estas ponindo: {e}")

# -------------------------
# FRAME: PRODUCCIÓN
# -------------------------
class ProductionFrame(ttk.Frame):
    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.db = db
        # CORREGIDO: quitar comilla extra
        self.pack(fill="both", expand=True)

        top = ttk.Frame(self)
        top.pack(side="top", fill="x", padx=6, pady=6)
        ttk.Button(top, text="Calcular prendas posibles (con stock actual)", command=self.calculate_possible).pack(side="left", padx=6)
        ttk.Button(top, text="Marcar pedidos completados (100%)", command=self.mark_completed).pack(side="left", padx=6)
        ttk.Button(top, text="Refrescar", command=self.refresh).pack(side="left", padx=6)

        # Tabla rápida de pedidos con progreso y prendas posibles
        cols = ("Numero","Cliente","Producto","Cantidad de Producto Pedido","tela_por_unidad_m","estado","posible_con_stock")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.refresh()

    def refresh(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        pedidos = self.db.list_pedidos()
        total_meters = self.db.total_metros_disponibles()
        for o in pedidos:
            possible = garments_possible_from_inventario(total_meters, o[5] or 0)
            self.tree.insert("", "end", values=(o[0], o[1], o[2], o[4], f"{(o[5] or 0):.2f}", o[6], possible))

    def calculate_possible(self):
        total_meters = self.db.total_metros_disponibles()
        if total_meters <= 0:
            messagebox.showinfo("Cálculo", "No hay metros disponibles en inventario.")
            return
        pedidos = self.db.list_pedidos()
        out = []
        for o in pedidos:
            possible = garments_possible_from_inventario(total_meters, o[5] or 0)
            out.append((o[0], o[2], o[4], o[5], possible))
        # show in a popup
        text = "Metros totales disponibles: {:.2f}\n\n".format(total_meters)
        for pid, productoo, qty, fabric, poss in out:
            text += f"Pedido #{pid} {productoo} - requerido por prenda {fabric:.2f} m - pedido {qty} - posible con stock: {poss}\n"
        messagebox.showinfo("Prendas posibles", text)

    def mark_completed(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selecciona", "Selecciona pedido(s) para marcar completado")
            return
        for s in sel:
            pid = self.tree.item(s)["values"][0]
            self.db.update_order(pid, estado="100%")
        messagebox.showinfo("Producción", "Pedidos marcados como 100%")
        self.refresh()

# -------------------------
# FRAME: REPORTES
# -------------------------
class ReportsFrame(ttk.Frame):
    def __init__(self, parent, db: Database):
        super().__init__(parent)
        self.db = db
        self.pack(fill="both", expand=True)
        top = ttk.Frame(self)
        top.pack(side="top", fill="x", padx=6, pady=6)
        ttk.Button(top, text="Resumen inventario", command=self.show_inventario_summary).pack(side="left", padx=4)
        ttk.Button(top, text="Reporte producción (por estado)", command=self.show_productooion_summary).pack(side="left", padx=4)
        
        

        self.txt = tk.Text(self, wrap="word")
        self.txt.pack(fill="both", expand=True, padx=6, pady=6)
        self.refresh()

    def refresh(self):
        self.txt.delete("1.0", tk.END)
        self.txt.insert(tk.END, "Usa los botones arriba para generar reportes.\n")

    def show_inventario_summary(self):
        rows = self.db.list_inventario()
        total_meters = self.db.total_metros_disponibles()
        total_value = self.db.total_inventario_value()
        text = f"Total metros disponibles: {total_meters:.2f} m\nValor total inventario: ${total_value:.2f}\n\nDetalle:\n"
        for r in rows:
            meters = compute_metros_disponibles(r)
            text += f"- {r[1]}: {r[5] or 0:.2f} kg, {meters:.2f} m disponibles, costo unitario ${r[4] or 0:.2f}\n"
        self.txt.delete("1.0", tk.END)
        self.txt.insert(tk.END, text)

    def show_productooion_summary(self):
        pedidos = self.db.list_pedidos()
        counts = {"25%":0,"50%":0,"75%":0,"100%":0}
        for o in pedidos:
            s = o[6] or "25%"
            if s not in counts: counts[s] = 0
            counts[s] += 1
        text = "Resumen por estado de producción:\n"
        for k,v in counts.items():
            text += f"- {k}: {v} pedidos\n"
        text += "\nPedidos:\n"
        for o in pedidos:
            text += f"#{o[0]} - {o[2]} - cant {o[4]} - estado {o[6]} - cliente {o[1]}\n"
        self.txt.delete("1.0", tk.END)
        self.txt.insert(tk.END, text)

# -------------------------
# Ejecutar la app
# -------------------------
def seed_demo_data(db: Database):
    # opcional: si la BD está vacía, añadir datos demo para mostrar funcionalidades
    if db.list_inventario():
        return
    db.add_inventario("Tela poliéster", "Proveedor A", "2025-01-10", 7800.00, 10.0, 1.8, 5, "Tela para uniformes - color azul")
    db.add_inventario("Tela de algodón", "El Dueño en Tela", "2025-02-05", 6000.00, 10.0, 100.0, 0, "Carrete")
    db.add_inventario("Tela de lino", "Donde se compra la tela ", "2025-03-02", 5800.00, 25.00, 1.0, 0, "Unidad")
    db.add_order("Colegio San José de Maipo", "Polera", "M", 50, 0.8, "25%")
    db.add_order("Alberto Widmer", "Pantalón", "L", 10, 1.2, "25%")
    db.add_order("Colegio Las Araucarias", "Uniforme", "S", 120, 1.0, "50%")

if __name__ == "__main__":
    app = ENMODAApp()
    # Seed demo si está vacío (quita esto si no quieres datos demo)
    seed_demo_data(app.db)
    app.mainloop()
