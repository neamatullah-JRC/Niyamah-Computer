import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageOps, ImageEnhance, ImageFilter, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as pdfcanvas
import os
import tempfile
import webbrowser
from math import ceil

MM_TO_POINTS = 2.83465  # 1 mm in points (PDF units)

class ProfessionalPhotoLayoutTool:
    def __init__(self, root):
        self.root = root
        #self.root.title("Professional Photo Layout Tool")
        #self.root.geometry("1000x700")
        
        # Configuration
        self.passport_size = (413, 531)  # px
        self.stamp_size = (236, 295)     # px
        self.serial_size = (150, 150)    # px
        self.serial_number = 1
        
        # Application state
        self.original_image = None
        self.image = None
        self.tk_img = None
        self.crop_rect = None
        self.crop_coords = None
        self.cropped_image = None
        self.layout_preview = None
        
        # UI Setup
        self.setup_ui()
        
        # Bindings
        self.root.bind("<Control-o>", lambda e: self.load_image())
        self.root.bind("<Control-s>", lambda e: self.show_export_options())
        
    def setup_ui(self):
        # Main container
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left panel - tools
        left_panel = ttk.Frame(main_frame, width=250)
        left_panel.pack(side=tk.LEFT, fill=tk.Y)
        
        # Tool buttons
        tool_frame = ttk.LabelFrame(left_panel, text="Workflow", padding=10)
        tool_frame.pack(fill=tk.X, pady=5)
        
        ttk.Button(tool_frame, text="1. Load Image", command=self.load_image).pack(fill=tk.X, pady=5)
        ttk.Button(tool_frame, text="2. Manual Crop", command=self.start_crop, state=tk.DISABLED).pack(fill=tk.X, pady=5)
        self.crop_btn = ttk.Button(tool_frame, text="3. Confirm Crop", command=self.confirm_crop, state=tk.DISABLED)
        self.crop_btn.pack(fill=tk.X, pady=5)
        ttk.Button(tool_frame, text="4. Generate Layout", command=self.generate_layout, state=tk.DISABLED).pack(fill=tk.X, pady=5)
        ttk.Button(tool_frame, text="5. Export", command=self.show_export_options, state=tk.DISABLED).pack(fill=tk.X, pady=5)
        
        # Serial number controls
        serial_frame = ttk.LabelFrame(left_panel, text="Serial Number", padding=10)
        serial_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(serial_frame, text="Starting Number:").pack(anchor=tk.W)
        self.serial_var = tk.IntVar(value=1)
        ttk.Spinbox(serial_frame, from_=1, to=999, textvariable=self.serial_var).pack(fill=tk.X)
        
        # Main image canvas
        self.canvas_frame = ttk.Frame(main_frame)
        self.canvas_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self.canvas = tk.Canvas(self.canvas_frame, bg="lightgray", cursor="cross")
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbars
        h_scroll = ttk.Scrollbar(self.canvas_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        v_scroll = ttk.Scrollbar(self.canvas_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.canvas.configure(xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        self.canvas.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        
        # Status bar
        self.status_bar = ttk.Label(self.root, text="Ready", relief=tk.SUNKEN)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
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
            self.enable_buttons(1)
            self.update_status(f"Loaded: {os.path.basename(path)} - Please manually crop the area")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load image:\n{str(e)}")
            
    def display_image(self):
        if not self.image:
            return
            
        self.tk_img = ImageTk.PhotoImage(self.image)
        
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_img)
        
        # Update scroll region
        self.canvas.configure(scrollregion=(
            0, 0, 
            max(self.canvas.winfo_width(), self.tk_img.width()),
            max(self.canvas.winfo_height(), self.tk_img.height())
        ))
        
    def start_crop(self):
        self.canvas.bind("<ButtonPress-1>", self.on_crop_start)
        self.canvas.bind("<B1-Motion>", self.on_crop_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_crop_end)
        self.update_status("Drag to create crop area")
        
    def on_crop_start(self, event):
        self.start_x = self.canvas.canvasx(event.x)
        self.start_y = self.canvas.canvasy(event.y)
        
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            
        self.crop_rect = self.canvas.create_rectangle(
            self.start_x, self.start_y, 
            self.start_x, self.start_y,
            outline="red", width=2, dash=(4, 4)
        )
        
    def on_crop_drag(self, event):
        cur_x = self.canvas.canvasx(event.x)
        cur_y = self.canvas.canvasy(event.y)
        
        self.canvas.coords(
            self.crop_rect,
            self.start_x, self.start_y,
            cur_x, cur_y
        )
        
    def on_crop_end(self, event):
        self.crop_coords = self.canvas.coords(self.crop_rect)
        self.enable_buttons(2)
        self.update_status("Crop area selected - Confirm or adjust")
        
    def confirm_crop(self):
        if not self.crop_coords:
            return
            
        x1, y1, x2, y2 = self.crop_coords
        img_x1, img_y1 = max(0, int(x1)), max(0, int(y1))
        img_x2, img_y2 = min(self.image.width, int(x2)), min(self.image.height, int(y2))
        
        self.cropped_image = self.image.crop((img_x1, img_y1, img_x2, img_y2))
        self.enable_buttons(3)
        self.update_status("Crop confirmed - Ready to generate layout")
        
    def generate_layout(self):
        if not self.cropped_image:
            return
            
        # Create layout image
        layout_width = (self.passport_size[0] * 4) + (self.stamp_size[0] * 4) + self.serial_size[0] + 40  # 40px padding
        layout_height = max(self.passport_size[1], self.stamp_size[1], self.serial_size[1]) + 20
        
        layout = Image.new("RGB", (layout_width, layout_height), "white")
        draw = ImageDraw.Draw(layout)
        
        # Add passport photos (4x)
        x_offset = 10
        for i in range(4):
            passport = self.cropped_image.resize(self.passport_size, Image.LANCZOS)
            layout.paste(passport, (x_offset, 10))
            x_offset += self.passport_size[0] + 5
            
        # Add stamp photos (4x)
        for i in range(4):
            stamp = self.cropped_image.resize(self.stamp_size, Image.LANCZOS)
            layout.paste(stamp, (x_offset, 10))
            x_offset += self.stamp_size[0] + 5
            
        # Add serial number image
        serial_img = Image.new("RGB", self.serial_size, "white")
        serial_draw = ImageDraw.Draw(serial_img)
        try:
            font = ImageFont.truetype("arial.ttf", 24)
        except:
            font = ImageFont.load_default()
        
        serial_draw.text(
            (self.serial_size[0]//2, self.serial_size[1]//2),
            str(self.serial_var.get()),
            fill="black",
            font=font,
            anchor="mm"
        )
        
        layout.paste(serial_img, (x_offset, 10))
        
        # Save layout preview
        self.layout_preview = layout
        self.show_layout_preview()
        self.enable_buttons(4)
        self.update_status("Layout generated - Ready to export")
        
    def show_layout_preview(self):
        preview_win = tk.Toplevel(self.root)
        preview_win.title("Layout Preview")
        
        # Center the window
        window_width = min(1000, self.layout_preview.width + 20)
        window_height = min(700, self.layout_preview.height + 20)
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2
        preview_win.geometry(f"{window_width}x{window_height}+{x}+{y}")
        
        # Display layout
        tk_preview = ImageTk.PhotoImage(self.layout_preview)
        
        canvas = tk.Canvas(preview_win, width=window_width, height=window_height)
        canvas.pack(fill=tk.BOTH, expand=True)
        canvas.create_image(10, 10, anchor=tk.NW, image=tk_preview)
        
        # Keep reference to prevent garbage collection
        canvas.image = tk_preview
        
    def show_export_options(self):
        if not self.layout_preview:
            return
            
        export_win = tk.Toplevel(self.root)
        export_win.title("Export Options")
        
        # Center the window
        export_win.geometry("400x200")
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - 400) // 2
        y = (screen_height - 200) // 2
        export_win.geometry(f"+{x}+{y}")
        
        # Export options
        ttk.Label(export_win, text="Export Format:").pack(pady=10)
        
        btn_frame = ttk.Frame(export_win)
        btn_frame.pack(pady=10)
        
        ttk.Button(btn_frame, text="PDF", command=self.export_pdf).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="JPG", command=self.export_jpg).pack(side=tk.LEFT, padx=10)
        
    def export_pdf(self):
        file = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")])
        if not file:
            return
            
        try:
            c = pdfcanvas.Canvas(file, pagesize=A4)
            c.drawImage(self.layout_preview, 50, 50, width=self.layout_preview.width, height=self.layout_preview.height)
            c.save()
            
            self.update_status(f"PDF exported successfully: {file}")
            if messagebox.askyesno("Success", "PDF exported successfully. Would you like to open it now?"):
                webbrowser.open(file)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export PDF:\n{str(e)}")
            
    def export_jpg(self):
        file = filedialog.asksaveasfilename(
            defaultextension=".jpg",
            filetypes=[("JPG files", "*.jpg")])
        if not file:
            return
            
        try:
            self.layout_preview.save(file, quality=95)
            self.update_status(f"JPG exported successfully: {file}")
            if messagebox.askyesno("Success", "Image exported successfully. Would you like to open it now?"):
                webbrowser.open(file)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export JPG:\n{str(e)}")
            
    def enable_buttons(self, step):
        # Enable buttons up to the current step
        for i, btn in enumerate(self.canvas_frame.winfo_children()[1:5], start=1):
            if i <= step:
                btn.config(state=tk.NORMAL)
            else:
                btn.config(state=tk.DISABLED)
                
    def update_status(self, message):
        self.status_bar.config(text=message)

if __name__ == "__main__":
    root = tk.Tk()
    app = ProfessionalPhotoLayoutTool(root)
    root.mainloop()