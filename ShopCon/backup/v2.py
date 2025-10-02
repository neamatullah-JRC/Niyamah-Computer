import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageOps, ImageEnhance
from reportlab.lib.pagesizes import A4, letter, legal, A3
from reportlab.pdfgen import canvas as pdfcanvas
import os
import tempfile
import webbrowser
from math import ceil

MM_TO_POINTS = 2.83465  # 1 mm in points (PDF units)

class ImageCropperApp:
    def __init__(self, parent):
        self.root = parent
        self.root.title("Professional Passport Photo Tool")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        # Configuration variables
        self.canvas_size = 600
        self.default_aspect = (35, 45)  # Standard passport photo size (mm)
        self.page_sizes = {
            "A4 (210×297mm)": A4,
            "Letter (216×279mm)": letter,
            "Legal (216×356mm)": legal,
            "A3 (297×420mm)": A3
        }
        
        # Application state
        self.image = None
        self.tk_img = None
        self.original_image = None
        self.crop_rect = None
        self.grid_lines = []
        self.cropped_images = []
        self.start_x = self.start_y = 0
        self.rect_id = None
        self.dragging = False
        self.resizing = False
        self.drag_offset_x = 0
        self.drag_offset_y = 0
        self.fixed_aspect = True
        self.aspect_ratio = self.default_aspect[0] / self.default_aspect[1]
        self.resize_dir = None
        self.min_crop_size = 20
        self.zoom_level = 1.0
        self.image_position = (0, 0)
        self.current_filter = "None"
        
        # Build the interface
        self.setup_ui()
        self.create_menu()
        
        # Bind keyboard shortcuts
        self.root.bind("<Control-o>", lambda e: self.load_image())
        self.root.bind("<Control-s>", lambda e: self.open_export_form())
        self.root.bind("<Delete>", lambda e: self.delete_crop())
        self.root.bind("<Control-z>", lambda e: self.undo_last_crop())
        self.root.bind("<Control-plus>", lambda e: self.adjust_zoom(1.1))
        self.root.bind("<Control-minus>", lambda e: self.adjust_zoom(0.9))
        self.root.bind("<Control-0>", lambda e: self.reset_zoom())
        
    def setup_ui(self):
        # Main container
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Left panel - tools and preview
        left_panel = ttk.Frame(main_frame, width=200)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
        
        # Tool buttons
        tool_frame = ttk.LabelFrame(left_panel, text="Tools", padding=5)
        tool_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Button(tool_frame, text="Load Image", command=self.load_image).pack(fill=tk.X, pady=2)
        ttk.Button(tool_frame, text="Crop & Add", command=self.crop_and_add).pack(fill=tk.X, pady=2)
        ttk.Button(tool_frame, text="Delete Crop", command=self.delete_crop).pack(fill=tk.X, pady=2)
        ttk.Button(tool_frame, text="Undo Last", command=self.undo_last_crop).pack(fill=tk.X, pady=2)
        ttk.Button(tool_frame, text="Clear All", command=self.clear_all_crops).pack(fill=tk.X, pady=2)
        
        # Aspect ratio controls
        aspect_frame = ttk.LabelFrame(left_panel, text="Aspect Ratio (mm)", padding=5)
        aspect_frame.pack(fill=tk.X, pady=5)
        
        self.aspect_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(aspect_frame, text="Fixed Aspect", variable=self.aspect_var, 
                       command=self.toggle_aspect).pack(anchor=tk.W)
        
        self.width_var = tk.IntVar(value=self.default_aspect[0])
        self.height_var = tk.IntVar(value=self.default_aspect[1])
        
        ttk.Label(aspect_frame, text="Width:").pack(anchor=tk.W)
        ttk.Spinbox(aspect_frame, from_=10, to=100, width=5, textvariable=self.width_var,
                   command=self.update_aspect_ratio).pack(fill=tk.X)
        
        ttk.Label(aspect_frame, text="Height:").pack(anchor=tk.W, pady=(5, 0))
        ttk.Spinbox(aspect_frame, from_=10, to=100, width=5, textvariable=self.height_var,
                   command=self.update_aspect_ratio).pack(fill=tk.X)
        
        # Image adjustments
        adjust_frame = ttk.LabelFrame(left_panel, text="Image Adjustments", padding=5)
        adjust_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(adjust_frame, text="Brightness:").pack(anchor=tk.W)
        self.brightness_slider = ttk.Scale(adjust_frame, from_=0.5, to=1.5, value=1.0,
                                         command=lambda v: self.adjust_image('brightness', float(v)))
        self.brightness_slider.pack(fill=tk.X)
        
        ttk.Label(adjust_frame, text="Contrast:").pack(anchor=tk.W, pady=(5, 0))
        self.contrast_slider = ttk.Scale(adjust_frame, from_=0.5, to=1.5, value=1.0,
                                       command=lambda v: self.adjust_image('contrast', float(v)))
        self.contrast_slider.pack(fill=tk.X)
        
        ttk.Label(adjust_frame, text="Filters:").pack(anchor=tk.W, pady=(5, 0))
        self.filter_var = tk.StringVar(value="None")
        filters = ["None", "Grayscale", "Sepia", "Black & White", "Blur"]
        ttk.OptionMenu(adjust_frame, self.filter_var, "None", *filters, 
                      command=self.apply_filter).pack(fill=tk.X)
        
        # Zoom controls
        zoom_frame = ttk.LabelFrame(left_panel, text="Zoom", padding=5)
        zoom_frame.pack(fill=tk.X, pady=5)
        
        zoom_btn_frame = ttk.Frame(zoom_frame)
        zoom_btn_frame.pack(fill=tk.X)
        
        ttk.Button(zoom_btn_frame, text="+", width=3, command=lambda: self.adjust_zoom(1.1)).pack(side=tk.LEFT)
        ttk.Button(zoom_btn_frame, text="-", width=3, command=lambda: self.adjust_zoom(0.9)).pack(side=tk.LEFT, padx=5)
        ttk.Button(zoom_btn_frame, text="Reset", command=self.reset_zoom).pack(side=tk.LEFT)
        
        # Cropped images preview
        preview_frame = ttk.LabelFrame(left_panel, text="Cropped Images (0)", padding=5)
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        self.preview_canvas = tk.Canvas(preview_frame, bg="#f0f0f0")
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)
        
        self.scrollbar = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, command=self.preview_canvas.yview)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.preview_canvas.configure(yscrollcommand=self.scrollbar.set)
        self.preview_canvas.bind('<Configure>', lambda e: self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all")))
        
        self.preview_container = ttk.Frame(self.preview_canvas)
        self.preview_canvas.create_window((0, 0), window=self.preview_container, anchor=tk.NW)
        
        # Main image canvas
        canvas_frame = ttk.Frame(main_frame)
        canvas_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self.canvas = tk.Canvas(canvas_frame, bg="lightgray", cursor="cross")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Canvas scrollbars
        h_scroll = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        v_scroll = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.canvas.configure(xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        self.canvas.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        # Canvas mouse bindings
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<Button-3>", self.on_right_click)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Control-MouseWheel>", self.on_ctrl_mouse_wheel)
        
        # Status bar
        self.status_bar = ttk.Label(self.root, text="Ready", relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Tooltips
        self.create_tooltips()
        
    def create_menu(self):
        menubar = tk.Menu(self.root)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open Image", command=self.load_image, accelerator="Ctrl+O")
        file_menu.add_command(label="Export PDF", command=self.open_export_form, accelerator="Ctrl+S")
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        menubar.add_cascade(label="File", menu=file_menu)
        
        # Edit menu
        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Undo Last Crop", command=self.undo_last_crop, accelerator="Ctrl+Z")
        edit_menu.add_command(label="Delete Crop", command=self.delete_crop, accelerator="Del")
        edit_menu.add_command(label="Clear All Crops", command=self.clear_all_crops)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        
        # View menu
        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Zoom In", command=lambda: self.adjust_zoom(1.1), accelerator="Ctrl++")
        view_menu.add_command(label="Zoom Out", command=lambda: self.adjust_zoom(0.9), accelerator="Ctrl+-")
        view_menu.add_command(label="Reset Zoom", command=self.reset_zoom, accelerator="Ctrl+0")
        menubar.add_cascade(label="View", menu=view_menu)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="User Guide", command=self.show_help)
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        
        self.root.config(menu=menubar)
        
    def create_tooltips(self):
        from tkinter.tix import Balloon
        tooltip = Balloon(self.root)
        
        tooltip.bind_widget(self.canvas, balloonmsg="Click and drag to create crop area. Right-click to remove.")
        tooltip.bind_widget(self.preview_canvas, balloonmsg="Preview of cropped images. Click delete to remove.")
        
    def load_image(self):
        path = filedialog.askopenfilename(
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff"),
                      ("All files", "*.*")])
        if not path:
            return
            
        try:
            self.original_image = Image.open(path).convert("RGB")
            self.image = self.original_image.copy()
            self.display_image()
            self.delete_crop()
            self.update_status(f"Loaded: {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load image:\n{str(e)}")
            
    def display_image(self):
        if not self.image:
            return
            
        img_w, img_h = self.image.size
        zoomed_w, zoomed_h = int(img_w * self.zoom_level), int(img_h * self.zoom_level)
        
        img_copy = self.image.resize((zoomed_w, zoomed_h), Image.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(img_copy)
        
        self.canvas.delete("all")
        self.image_position = (
            (self.canvas.winfo_width() - self.tk_img.width()) // 2,
            (self.canvas.winfo_height() - self.tk_img.height()) // 2
        )
        self.canvas.create_image(
            self.image_position[0], 
            self.image_position[1], 
            anchor=tk.NW, 
            image=self.tk_img,
            tags="image"
        )
        
        # Update scroll region
        self.canvas.configure(scrollregion=(
            0, 0, 
            max(self.canvas.winfo_width(), self.tk_img.width()),
            max(self.canvas.winfo_height(), self.tk_img.height())
        ))
        
    def adjust_zoom(self, factor):
        if not self.image:
            return
            
        self.zoom_level *= factor
        self.zoom_level = max(0.1, min(self.zoom_level, 5.0))  # Limit zoom range
        self.display_image()
        self.update_status(f"Zoom: {int(self.zoom_level * 100)}%")
        
    def reset_zoom(self):
        self.zoom_level = 1.0
        self.display_image()
        self.update_status("Zoom reset to 100%")
        
    def update_aspect_ratio(self):
        if self.aspect_var.get():
            self.aspect_ratio = self.width_var.get() / self.height_var.get()
            if self.crop_rect:
                x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
                width = x2 - x1
                height = width / self.aspect_ratio
                self.canvas.coords(self.crop_rect, x1, y1, x1 + width, y1 + height)
                self.draw_crop_grid()
                
    def toggle_aspect(self):
        self.fixed_aspect = self.aspect_var.get()
        self.update_aspect_ratio()
        
    def draw_crop_grid(self):
        # Clear existing grid lines
        for line in self.grid_lines:
            self.canvas.delete(line)
        self.grid_lines.clear()

        if not self.crop_rect:
            return

        x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
        third_w = (x2 - x1) / 3
        third_h = (y2 - y1) / 3

        # Draw rule of thirds grid
        for i in range(1, 3):
            x = x1 + i * third_w
            line = self.canvas.create_line(x, y1, x, y2, fill="blue", dash=(2, 2), tags="grid")
            self.grid_lines.append(line)

        for i in range(1, 3):
            y = y1 + i * third_h
            line = self.canvas.create_line(x1, y, x2, y, fill="blue", dash=(2, 2), tags="grid")
            self.grid_lines.append(line)
            
        # Draw center crosshair
        center_x = x1 + (x2 - x1) / 2
        center_y = y1 + (y2 - y1) / 2
        cross_size = min((x2 - x1), (y2 - y1)) * 0.2
        
        h_line = self.canvas.create_line(
            center_x - cross_size, center_y, 
            center_x + cross_size, center_y,
            fill="red", width=1, tags="grid"
        )
        v_line = self.canvas.create_line(
            center_x, center_y - cross_size, 
            center_x, center_y + cross_size,
            fill="red", width=1, tags="grid"
        )
        self.grid_lines.extend([h_line, v_line])
        
    def on_mouse_down(self, event):
        if not self.image:
            return

        # Convert to canvas coordinates
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        if self.crop_rect:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            if self.is_on_edge(x, y, x1, y1, x2, y2):
                self.resizing = True
                self.start_x, self.start_y = x, y
                self.resize_dir = self.get_resize_direction(x, y, x1, y1, x2, y2)
                return
            elif x1 < x < x2 and y1 < y < y2:
                self.dragging = True
                self.drag_offset_x = x - x1
                self.drag_offset_y = y - y1
                return

        self.start_x, self.start_y = x, y
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            for line in self.grid_lines:
                self.canvas.delete(line)
                
        self.rect_id = self.canvas.create_rectangle(x, y, x, y, 
                                                  outline="red", 
                                                  width=2,
                                                  dash=(4, 4),
                                                  tags="crop_rect")
        self.crop_rect = self.rect_id
        
    def get_resize_direction(self, x, y, x1, y1, x2, y2):
        edge_size = 8
        if abs(x - x1) <= edge_size and abs(y - y1) <= edge_size:
            return "nw"
        elif abs(x - x2) <= edge_size and abs(y - y1) <= edge_size:
            return "ne"
        elif abs(x - x1) <= edge_size and abs(y - y2) <= edge_size:
            return "sw"
        elif abs(x - x2) <= edge_size and abs(y - y2) <= edge_size:
            return "se"
        elif abs(x - x1) <= edge_size:
            return "w"
        elif abs(x - x2) <= edge_size:
            return "e"
        elif abs(y - y1) <= edge_size:
            return "n"
        elif abs(y - y2) <= edge_size:
            return "s"
        return None
        
    def is_on_edge(self, x, y, x1, y1, x2, y2, edge_size=8):
        return (abs(x - x1) <= edge_size or abs(x - x2) <= edge_size or
                abs(y - y1) <= edge_size or abs(y - y2) <= edge_size)
                
    def on_mouse_move(self, event):
        if not self.image or not self.crop_rect:
            return
            
        # Convert to canvas coordinates
        x = self.canvas.canvasx(event.x)
        y = self.canvas.canvasy(event.y)
        
        if self.dragging:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            width = x2 - x1
            height = y2 - y1
            new_x1 = x - self.drag_offset_x
            new_y1 = y - self.drag_offset_y
            new_x2 = new_x1 + width
            new_y2 = new_y1 + height

            # Constrain to image bounds
            img_x1, img_y1 = self.image_position
            img_x2 = img_x1 + self.tk_img.width()
            img_y2 = img_y1 + self.tk_img.height()
            
            new_x1 = max(img_x1, min(new_x1, img_x2 - width))
            new_y1 = max(img_y1, min(new_y1, img_y2 - height))
            new_x2 = new_x1 + width
            new_y2 = new_y1 + height

            self.canvas.coords(self.crop_rect, new_x1, new_y1, new_x2, new_y2)
            self.draw_crop_grid()

        elif self.resizing:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            dx = x - self.start_x
            dy = y - self.start_y
            
            if self.resize_dir == "nw":
                new_x1, new_y1 = x1 + dx, y1 + dy
                if self.fixed_aspect:
                    change = max(dx, dy)
                    new_x1 = x1 + change
                    new_y1 = y1 + change / self.aspect_ratio
                new_x2, new_y2 = x2, y2
            elif self.resize_dir == "ne":
                new_x1, new_y1 = x1, y1 + dy
                new_x2, new_y2 = x2 + dx, y2
                if self.fixed_aspect:
                    change = max(dx, dy)
                    new_x2 = x2 + change
                    new_y1 = y1 + change / self.aspect_ratio
            elif self.resize_dir == "sw":
                new_x1, new_y1 = x1 + dx, y1
                new_x2, new_y2 = x2, y2 + dy
                if self.fixed_aspect:
                    change = max(dx, dy)
                    new_x1 = x1 + change
                    new_y2 = y2 + change / self.aspect_ratio
            elif self.resize_dir == "se":
                new_x1, new_y1 = x1, y1
                new_x2, new_y2 = x2 + dx, y2 + dy
                if self.fixed_aspect:
                    change = max(dx, dy)
                    new_x2 = x2 + change
                    new_y2 = y2 + change / self.aspect_ratio
            elif self.resize_dir == "n":
                new_x1, new_y1 = x1, y1 + dy
                new_x2, new_y2 = x2, y2
            elif self.resize_dir == "s":
                new_x1, new_y1 = x1, y1
                new_x2, new_y2 = x2, y2 + dy
            elif self.resize_dir == "w":
                new_x1, new_y1 = x1 + dx, y1
                new_x2, new_y2 = x2, y2
            elif self.resize_dir == "e":
                new_x1, new_y1 = x1, y1
                new_x2, new_y2 = x2 + dx, y2
            
            # Ensure minimum size and constrain to image bounds
            min_size = self.min_crop_size * self.zoom_level
            width = new_x2 - new_x1
            height = new_y2 - new_y1
            
            if width < min_size:
                if self.resize_dir in ["w", "nw", "sw"]:
                    new_x1 = new_x2 - min_size
                else:
                    new_x2 = new_x1 + min_size
                    
            if height < min_size:
                if self.resize_dir in ["n", "nw", "ne"]:
                    new_y1 = new_y2 - min_size
                else:
                    new_y2 = new_y1 + min_size
            
            # Constrain to image bounds
            img_x1, img_y1 = self.image_position
            img_x2 = img_x1 + self.tk_img.width()
            img_y2 = img_y1 + self.tk_img.height()
            
            new_x1 = max(img_x1, min(new_x1, img_x2 - min_size))
            new_y1 = max(img_y1, min(new_y1, img_y2 - min_size))
            new_x2 = min(img_x2, max(new_x2, img_x1 + min_size))
            new_y2 = min(img_y2, max(new_y2, img_y1 + min_size))
            
            # Maintain aspect ratio if needed
            if self.fixed_aspect and self.resize_dir in ["nw", "ne", "sw", "se", "e", "w"]:
                width = new_x2 - new_x1
                height = width / self.aspect_ratio
                if self.resize_dir in ["nw", "w", "sw"]:
                    new_y2 = new_y1 + height
                else:
                    new_y1 = new_y2 - height
            
            self.canvas.coords(self.crop_rect, new_x1, new_y1, new_x2, new_y2)
            self.draw_crop_grid()
            self.start_x, self.start_y = x, y
            
        else:  # Creating new crop
            if self.fixed_aspect:
                dx = x - self.start_x
                dy = dx / self.aspect_ratio
                end_x = self.start_x + dx
                end_y = self.start_y + dy
                self.canvas.coords(self.crop_rect, self.start_x, self.start_y, end_x, end_y)
            else:
                self.canvas.coords(self.crop_rect, self.start_x, self.start_y, x, y)
            self.draw_crop_grid()
            
    def on_mouse_up(self, event):
        self.dragging = False
        self.resizing = False
        self.resize_dir = None
        
    def on_right_click(self, event):
        self.delete_crop()
        
    def on_mouse_wheel(self, event):
        # Scroll vertically
        self.canvas.yview_scroll(-1 * (event.delta // 120), "units")
        
    def on_ctrl_mouse_wheel(self, event):
        # Zoom with Ctrl+MouseWheel
        if event.delta > 0:
            self.adjust_zoom(1.1)
        else:
            self.adjust_zoom(0.9)
            
    def delete_crop(self):
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            self.crop_rect = None
        for line in self.grid_lines:
            self.canvas.delete(line)
        self.grid_lines.clear()
        
    def crop_and_add(self):
        if not self.crop_rect or not self.image:
            messagebox.showwarning("Warning", "Please load an image and select a crop area first.")
            return

        # Get canvas coordinates of crop rectangle
        x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
        
        # Convert to image coordinates (accounting for zoom and position)
        img_x1, img_y1 = self.image_position
        scale_x = self.image.width / self.tk_img.width()
        scale_y = self.image.height / self.tk_img.height()
        
        real_x1 = int((x1 - img_x1) * scale_x)
        real_y1 = int((y1 - img_y1) * scale_y)
        real_x2 = int((x2 - img_x1) * scale_x)
        real_y2 = int((y2 - img_y1) * scale_y)
        
        # Validate coordinates
        img_w, img_h = self.image.size
        real_x1 = max(0, min(real_x1, img_w))
        real_y1 = max(0, min(real_y1, img_h))
        real_x2 = max(0, min(real_x2, img_w))
        real_y2 = max(0, min(real_y2, img_h))
        
        if real_x2 <= real_x1 or real_y2 <= real_y1:
            messagebox.showwarning("Warning", "Invalid crop area.")
            return

        # Perform the crop
        cropped = self.image.crop((real_x1, real_y1, real_x2, real_y2))
        
        # Apply selected filter if any
        if self.filter_var.get() != "None":
            cropped = self.apply_filter_to_image(cropped, self.filter_var.get())
            
        # Save to temporary file
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        cropped.save(temp_file.name, quality=95)
        temp_file.close()
        
        # Add to cropped images list
        self.cropped_images.append({
            "image": cropped,
            "path": temp_file.name,
            "original_coords": (real_x1, real_y1, real_x2, real_y2)
        })
        
        self.update_preview()
        self.update_status(f"Crop added. Total: {len(self.cropped_images)}")
        
    def apply_filter_to_image(self, image, filter_name):
        if filter_name == "Grayscale":
            return ImageOps.grayscale(image)
        elif filter_name == "Sepia":
            return self.apply_sepia(image)
        elif filter_name == "Black & White":
            return image.convert("1")
        elif filter_name == "Blur":
            return image.filter(ImageFilter.BLUR)
        return image
        
    def apply_sepia(self, image):
        width, height = image.size
        pixels = image.load()
        
        for py in range(height):
            for px in range(width):
                r, g, b = image.getpixel((px, py))
                
                tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                
                pixels[px, py] = (
                    min(255, tr),
                    min(255, tg),
                    min(255, tb)
                )
        return image
        
    def apply_filter(self, filter_name):
        self.current_filter = filter_name
        if not self.image:
            return
            
        if filter_name == "None":
            self.image = self.original_image.copy()
        else:
            self.image = self.apply_filter_to_image(self.original_image.copy(), filter_name)
            
        self.display_image()
        
    def adjust_image(self, adjustment, value):
        if not self.image:
            return
            
        if adjustment == 'brightness':
            enhancer = ImageEnhance.Brightness(self.original_image)
            self.image = enhancer.enhance(value)
        elif adjustment == 'contrast':
            enhancer = ImageEnhance.Contrast(self.original_image)
            self.image = enhancer.enhance(value)
            
        if self.current_filter != "None":
            self.image = self.apply_filter_to_image(self.image, self.current_filter)
            
        self.display_image()
        
    def update_preview(self):
        # Clear previous previews
        for widget in self.preview_container.winfo_children():
            widget.destroy()
            
        # Update preview frame title
        preview_frame = self.preview_canvas.nametowidget(self.preview_container.winfo_parent())
        preview_frame.config(text=f"Cropped Images ({len(self.cropped_images)})")
        
        if not self.cropped_images:
            return
            
        # Create thumbnails in rows of 3
        row_frame = None
        for idx, data in enumerate(self.cropped_images):
            if idx % 3 == 0:
                row_frame = ttk.Frame(self.preview_container)
                row_frame.pack(fill=tk.X, pady=2)
                
            frame = ttk.Frame(row_frame, relief=tk.RIDGE, borderwidth=1)
            frame.pack(side=tk.LEFT, padx=2)
            
            # Create thumbnail
            thumb = data["image"].copy()
            thumb.thumbnail((80, 80))
            tk_thumb = ImageTk.PhotoImage(thumb)
            
            # Display thumbnail
            lbl = ttk.Label(frame, image=tk_thumb)
            lbl.image = tk_thumb
            lbl.pack(padx=2, pady=2)
            
            # Add delete button
            btn = ttk.Button(frame, text="✕", 
                           command=lambda i=idx: self.delete_cropped_image(i),
                           width=2)
            btn.pack(pady=(0, 2))
            
        # Update scroll region
        self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all"))
        
    def delete_cropped_image(self, index):
        if 0 <= index < len(self.cropped_images):
            try:
                os.unlink(self.cropped_images[index]["path"])
            except:
                pass
            del self.cropped_images[index]
            self.update_preview()
            self.update_status(f"Deleted crop {index + 1}. Remaining: {len(self.cropped_images)}")
            
    def undo_last_crop(self):
        if self.cropped_images:
            self.delete_cropped_image(len(self.cropped_images) - 1)
            
    def clear_all_crops(self):
        if not self.cropped_images:
            return
            
        if messagebox.askyesno("Confirm", "Delete all cropped images?"):
            for data in self.cropped_images:
                try:
                    os.unlink(data["path"])
                except:
                    pass
            self.cropped_images.clear()
            self.update_preview()
            self.update_status("All cropped images deleted")
            
    def open_export_form(self):
        if not self.cropped_images:
            messagebox.showwarning("Warning", "No cropped images to export.")
            return
            
        self.export_win = tk.Toplevel(self.root)
        self.export_win.title("Export Settings")
        self.export_win.transient(self.root)
        self.export_win.grab_set()
        
        # Center the window
        window_width = 400
        window_height = 400
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        self.export_win.geometry(f"{window_width}x{window_height}+{x}+{y}")
        
        # Main container
        main_frame = ttk.Frame(self.export_win, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Photo size settings
        size_frame = ttk.LabelFrame(main_frame, text="Photo Size (mm)", padding=10)
        size_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(size_frame, text="Width:").grid(row=0, column=0, sticky=tk.E, padx=2, pady=2)
        self.export_width_var = tk.DoubleVar(value=self.default_aspect[0])
        ttk.Spinbox(size_frame, from_=10, to=100, increment=0.1, width=6,
                   textvariable=self.export_width_var).grid(row=0, column=1, sticky=tk.W)
        
        ttk.Label(size_frame, text="Height:").grid(row=1, column=0, sticky=tk.E, padx=2, pady=2)
        self.export_height_var = tk.DoubleVar(value=self.default_aspect[1])
                ttk.Spinbox(size_frame, from_=10, to=100, increment=0.1, width=6,
                   textvariable=self.export_height_var).grid(row=1, column=1, sticky=tk.W)
        
        # Page settings
        page_frame = ttk.LabelFrame(main_frame, text="Page Settings", padding=10)
        page_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(page_frame, text="Page Size:").grid(row=0, column=0, sticky=tk.E, padx=2, pady=2)
        self.page_size_var = tk.StringVar(value="A4 (210×297mm)")
        page_menu = ttk.OptionMenu(page_frame, self.page_size_var, "A4 (210×297mm)", *self.page_sizes.keys())
        page_menu.grid(row=0, column=1, sticky=tk.W)
        
        ttk.Label(page_frame, text="Margin (mm):").grid(row=1, column=0, sticky=tk.E, padx=2, pady=2)
        self.margin_var = tk.DoubleVar(value=5.0)
        ttk.Spinbox(page_frame, from_=0, to=50, increment=1, width=6,
                   textvariable=self.margin_var).grid(row=1, column=1, sticky=tk.W)
        
        # Layout settings
        layout_frame = ttk.LabelFrame(main_frame, text="Layout", padding=10)
        layout_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(layout_frame, text="Photos per row (0=auto):").grid(row=0, column=0, sticky=tk.E, padx=2, pady=2)
        self.images_per_row_var = tk.IntVar(value=0)
        ttk.Spinbox(layout_frame, from_=0, to=20, width=6,
                   textvariable=self.images_per_row_var).grid(row=0, column=1, sticky=tk.W)
        
        ttk.Label(layout_frame, text="Photos per column (0=auto):").grid(row=1, column=0, sticky=tk.E, padx=2, pady=2)
        self.images_per_col_var = tk.IntVar(value=0)
        ttk.Spinbox(layout_frame, from_=0, to=20, width=6,
                   textvariable=self.images_per_col_var).grid(row=1, column=1, sticky=tk.W)
        
        ttk.Label(layout_frame, text="Spacing (mm):").grid(row=2, column=0, sticky=tk.E, padx=2, pady=2)
        self.spacing_var = tk.DoubleVar(value=3.0)
        ttk.Spinbox(layout_frame, from_=0, to=20, increment=0.5, width=6,
                   textvariable=self.spacing_var).grid(row=2, column=1, sticky=tk.W)
        
        # Export button
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(btn_frame, text="Export PDF", command=self.export_pdf).pack()
        
    def export_pdf(self):
        width_mm = self.export_width_var.get()
        height_mm = self.export_height_var.get()
        margin_mm = self.margin_var.get()
        spacing_mm = self.spacing_var.get()
        
        if width_mm <= 0 or height_mm <= 0:
            messagebox.showerror("Error", "Photo dimensions must be positive numbers.")
            return
            
        # Convert mm to points
        width_pt = width_mm * MM_TO_POINTS
        height_pt = height_mm * MM_TO_POINTS
        margin_pt = margin_mm * MM_TO_POINTS
        spacing_pt = spacing_mm * MM_TO_POINTS
        
        # Get selected page size
        page_size = self.page_sizes[self.page_size_var.get()]
        
        # Get output file path
        file = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")])
        if not file:
            return
            
        try:
            # Create PDF canvas
            c = pdfcanvas.Canvas(file, pagesize=page_size)
            page_width, page_height = page_size
            
            # Calculate layout
            images_per_row = self.images_per_row_var.get()
            images_per_col = self.images_per_col_var.get()
            
            if images_per_row <= 0:
                available_width = page_width - 2 * margin_pt
                images_per_row = int((available_width + spacing_pt) // (width_pt + spacing_pt))
                
            if images_per_col <= 0:
                available_height = page_height - 2 * margin_pt
                images_per_col = int((available_height + spacing_pt) // (height_pt + spacing_pt))
                
            max_per_page = images_per_row * images_per_col
            
            # Calculate starting position
            start_x = margin_pt
            start_y = page_height - margin_pt - height_pt
            
            # Export each cropped image
            for i, data in enumerate(self.cropped_images):
                page_index = i // max_per_page
                pos_index = i % max_per_page
                
                if pos_index == 0 and i > 0:
                    c.showPage()  # Start new page
                    start_y = page_height - margin_pt - height_pt  # Reset Y position
                
                # Calculate position
                col = pos_index % images_per_row
                row = pos_index // images_per_row
                
                x = start_x + col * (width_pt + spacing_pt)
                y = start_y - row * (height_pt + spacing_pt)
                
                # Draw image
                c.drawImage(data['path'], x, y, width=width_pt, height=height_pt)
                
            # Save PDF
            c.save()
            
            # Show success message
            self.update_status(f"PDF exported successfully: {file}")
            if messagebox.askyesno("Success", "PDF exported successfully. Would you like to open it now?"):
                webbrowser.open(file)
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export PDF:\n{str(e)}")
            
        finally:
            if hasattr(self, 'export_win'):
                self.export_win.destroy()
                
    def update_status(self, message):
        self.status_bar.config(text=message)
        
    def show_help(self):
        help_text = """Passport Photo Tool - User Guide

1. Load an image using File > Open or Ctrl+O
2. Adjust the crop area:
   - Click and drag to create a new crop
   - Drag edges to resize
   - Drag inside to move
   - Right-click to delete current crop
3. Use 'Crop & Add' to add the selection to your photos
4. Adjust image settings:
   - Brightness/Contrast sliders
   - Apply filters
   - Zoom in/out (Ctrl+Plus/Minus or Ctrl+MouseWheel)
5. Export to PDF with your preferred layout settings

Keyboard Shortcuts:
Ctrl+O - Open image
Ctrl+S - Export PDF
Ctrl+Z - Undo last crop
Delete - Delete current crop
Ctrl++/- - Zoom in/out
Ctrl+0 - Reset zoom
"""
        help_win = tk.Toplevel(self.root)
        help_win.title("User Guide")
        
        text = tk.Text(help_win, wrap=tk.WORD, padx=10, pady=10)
        text.insert(tk.END, help_text)
        text.config(state=tk.DISABLED)
        text.pack(fill=tk.BOTH, expand=True)
        
        btn_frame = ttk.Frame(help_win)
        btn_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(btn_frame, text="Close", command=help_win.destroy).pack()
        
    def show_about(self):
        about_win = tk.Toplevel(self.root)
        about_win.title("About Passport Photo Tool")
        
        about_text = """Passport Photo Tool
Version 2.0

A professional tool for cropping and arranging
passport photos for printing.

Features:
- Precise cropping with aspect ratio control
- Image adjustments and filters
- Flexible PDF export with multiple layout options
- Supports multiple page sizes
"""
        frame = ttk.Frame(about_win, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text=about_text, justify=tk.LEFT).pack()
        
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(btn_frame, text="Close", command=about_win.destroy).pack()

if __name__ == "__main__":
    root = tk.Tk()
    app = ImageCropperApp(root)
    root.mainloop()