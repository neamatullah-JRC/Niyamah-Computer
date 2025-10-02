import os
import json
import shutil
import ast
from tkinter import *
from tkinter import ttk, filedialog, messagebox

MODULES_JSON = "modules.json"
MODULES_DIR = "modules"

def detect_class_name(filepath):
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            node = ast.parse(f.read(), filename=filepath)
            for n in node.body:
                if isinstance(n, ast.ClassDef):
                    return n.name
    except Exception as e:
        print("Error detecting class name:", e)
    return ""

class ShopConApp:
    def __init__(self, root):
        self.root = root
        self.root.geometry("1000x650")
        self.root.title("ShopCon")

        self.sidebar_visible = True
        self.theme = StringVar(value="light")
        self.themes = {
            "light": {
                "bg": "#f9f9fb", "fg": "#2c2c2c",
                "button_bg": "#0078d7", "button_fg": "#ffffff",
                "button_active_bg": "#005ea6", "button_active_fg": "#ffffff",
                "font": ("Segoe UI", 12),
                "heading_font": ("Segoe UI", 24, "bold")
            },
            "dark": {
                "bg": "#1e1e1e", "fg": "#f5f5f5",
                "button_bg": "#3a3f4b", "button_fg": "#ffffff",
                "button_active_bg": "#5a6470", "button_active_fg": "#ffffff",
                "font": ("Segoe UI", 12),
                "heading_font": ("Segoe UI", 24, "bold")
            }
        }

        os.makedirs(MODULES_DIR, exist_ok=True)
        if not os.path.exists(MODULES_JSON):
            with open(MODULES_JSON, "w") as f:
                json.dump([], f)

        self.build_ui()

    def get_app_title(self):
        try:
            with open("app_title.txt", "r") as f:
                return f.read().strip() or "ShopCon Software"
        except:
            return "ShopCon Software"

    def build_ui(self):
        theme = self.themes[self.theme.get()]
        self.root.configure(bg=theme["bg"])

        self.sidebar = Frame(self.root, width=200, bg=theme["bg"])
        self.sidebar.pack(side=LEFT, fill=Y)

        self.toggle_btn = Button(self.sidebar, text="≡", command=self.toggle_sidebar,
                                 bg=theme["bg"], fg=theme["fg"], relief=FLAT,
                                 font=theme["heading_font"], bd=0)
        self.toggle_btn.pack(pady=10)

        Label(self.sidebar, text=self.get_app_title(), bg=theme["bg"],
              fg=theme["fg"], font=theme["heading_font"]).pack(pady=(0, 20))

        Button(self.sidebar, text="➕ Add Module", command=self.open_add_module_form,
               bg=theme["button_bg"], fg=theme["button_fg"], relief=FLAT,
               activebackground=theme["button_active_bg"],
               activeforeground=theme["button_active_fg"], font=theme["font"],
               padx=10, pady=10).pack(fill=X, padx=10, pady=5)

        self.module_buttons_frame = Frame(self.sidebar, bg=theme["bg"])
        self.module_buttons_frame.pack(fill=BOTH, expand=True)

        self.theme_option = OptionMenu(self.sidebar, self.theme, self.theme.get(), *self.themes.keys(), command=lambda _: self.reload_ui())
        self.theme_option.pack(pady=10)

        self.module_frame = Frame(self.root, bg=theme["bg"])
        self.module_frame.pack(side=RIGHT, fill=BOTH, expand=True)

        self.current_module = None
        self.load_module_buttons()
        self.load_first_module()

    def reload_ui(self):
        for widget in self.root.winfo_children():
            widget.destroy()
        self.build_ui()

    def toggle_sidebar(self):
        if self.sidebar_visible:
            self.sidebar.pack_forget()
        else:
            self.sidebar.pack(side=LEFT, fill=Y)
        self.sidebar_visible = not self.sidebar_visible

    def clear_module(self):
        for widget in self.module_frame.winfo_children():
            widget.destroy()

    def load_module_buttons(self):
        for widget in self.module_buttons_frame.winfo_children():
            widget.destroy()

        try:
            with open(MODULES_JSON, "r") as f:
                modules = json.load(f)

            for mod in modules:
                btn = Button(
                    self.module_buttons_frame, text=mod["name"],
                    command=lambda m=mod: self.load_dynamic_module(m),
                    bg=self.themes[self.theme.get()]["button_bg"],
                    fg=self.themes[self.theme.get()]["button_fg"],
                    activebackground=self.themes[self.theme.get()]["button_active_bg"],
                    activeforeground=self.themes[self.theme.get()]["button_active_fg"],
                    relief=FLAT, font=self.themes[self.theme.get()]["font"],
                    padx=10, pady=10
                )
                btn.pack(fill=X, padx=10, pady=2)
        except Exception as e:
            print("Error loading modules:", e)

    def load_dynamic_module(self, module_info):
        self.clear_module()
        try:
            module_path = f"{MODULES_DIR}.{os.path.splitext(os.path.basename(module_info['file']))[0]}"
            mod = __import__(module_path, fromlist=[module_info["class"]])
            klass = getattr(mod, module_info["class"])
            self.current_module = klass(self.module_frame)
        except Exception as e:
            messagebox.showerror("Module Load Error", str(e))

    def load_first_module(self):
        try:
            with open(MODULES_JSON, "r") as f:
                modules = json.load(f)
                if modules:
                    self.load_dynamic_module(modules[0])
        except:
            pass

    def open_add_module_form(self):
        win = Toplevel(self.root)
        win.title("Add New Module")
        win.geometry("400x300")
        theme = self.themes[self.theme.get()]
        win.configure(bg=theme["bg"])

        Label(win, text="Module Name", bg=theme["bg"], fg=theme["fg"], font=theme["font"]).pack(pady=(20, 5))
        module_name_var = StringVar()
        Entry(win, textvariable=module_name_var, font=theme["font"]).pack(pady=5)

        Label(win, text="Python File", bg=theme["bg"], fg=theme["fg"], font=theme["font"]).pack(pady=(10, 5))
        file_path_var = StringVar()
        Entry(win, textvariable=file_path_var, font=theme["font"]).pack(pady=5)

        Label(win, text="Class Name", bg=theme["bg"], fg=theme["fg"], font=theme["font"]).pack(pady=(10, 5))
        class_name_var = StringVar()
        Entry(win, textvariable=class_name_var, font=theme["font"]).pack(pady=5)

        def browse_file():
            filepath = filedialog.askopenfilename(filetypes=[("Python Files", "*.py")])
            if filepath:
                file_path_var.set(filepath)
                class_name = detect_class_name(filepath)
                if class_name:
                    class_name_var.set(class_name)

        Button(win, text="Browse", command=browse_file, bg=theme["button_bg"],
               fg=theme["button_fg"], font=theme["font"]).pack(pady=5)

        def submit():
            name = module_name_var.get().strip()
            filepath = file_path_var.get().strip()
            class_name = class_name_var.get().strip()

            if not name or not filepath or not class_name:
                messagebox.showwarning("Incomplete", "All fields are required")
                return

            try:
                dest_path = os.path.join(MODULES_DIR, os.path.basename(filepath))
                shutil.copy(filepath, dest_path)

                with open(MODULES_JSON, "r") as f:
                    modules = json.load(f)

                modules.append({
                    "name": name,
                    "file": os.path.basename(filepath),
                    "class": class_name
                })

                with open(MODULES_JSON, "w") as f:
                    json.dump(modules, f, indent=4)

                self.load_module_buttons()
                win.destroy()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        Button(win, text="Submit", command=submit, bg=theme["button_bg"],
               fg=theme["button_fg"], font=theme["font"]).pack(pady=10)

if __name__ == "__main__":
    root = Tk()
    app = ShopConApp(root)
    root.mainloop()
