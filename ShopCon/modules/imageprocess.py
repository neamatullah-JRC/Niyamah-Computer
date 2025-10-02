from tkinter import *
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as pdfcanvas
import os
import tempfile

MM_TO_POINTS = 2.83465  # 1 mm in points (PDF units)

class ImageCropperApp:
    def __init__(self, parent):
        self.root = parent
        self.canvas_size = 500
        self.image = None
        self.tk_img = None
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
        self.aspect_ratio = 40 / 50
        self.resize_dir = None
        self.min_crop_size = 20
        self.rect_coords = None

        self.build_ui()

    def build_ui(self):
        top_frame = Frame(self.root)
        top_frame.pack(pady=5, fill=X)

        Button(top_frame, text="Load Image", command=self.load_image).pack(side=LEFT, padx=5)
        Button(top_frame, text="Crop & Add", command=self.crop_and_add).pack(side=LEFT, padx=5)
        Button(top_frame, text="Delete Crop", command=self.delete_crop).pack(side=LEFT, padx=5)

        self.aspect_var = BooleanVar(value=True)
        Checkbutton(top_frame, text="Fixed Aspect (40x50)", variable=self.aspect_var, command=self.toggle_aspect).pack(side=LEFT, padx=5)

        Button(top_frame, text="Export PDF", command=self.open_export_form).pack(side=RIGHT, padx=5)

        self.canvas = Canvas(self.root, width=self.canvas_size, height=self.canvas_size, bg="lightgray", cursor="cross")
        self.canvas.pack(pady=5)

        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
        self.canvas.bind("<Button-3>", self.on_right_click)

        preview_label = Label(self.root, text="Cropped Images Preview:")
        preview_label.pack(anchor=W, padx=5)
        self.preview_frame = Frame(self.root)
        self.preview_frame.pack(fill=X, padx=5)

    def toggle_aspect(self):
        self.fixed_aspect = self.aspect_var.get()

    def load_image(self):
        path = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png")])
        if not path:
            return
        self.image = Image.open(path).convert("RGB")
        self.display_image()
        self.delete_crop()

    def display_image(self):
        img_copy = self.image.copy()
        img_copy.thumbnail((self.canvas_size, self.canvas_size), Image.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(img_copy)
        self.canvas.delete("all")
        self.canvas.create_image((self.canvas_size - self.tk_img.width()) // 2, (self.canvas_size - self.tk_img.height()) // 2, anchor=NW, image=self.tk_img)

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

        for i in range(1, 3):
            x = x1 + i * third_w
            line = self.canvas.create_line(x, y1, x, y2, fill="blue", dash=(2, 2))
            self.grid_lines.append(line)

        for i in range(1, 3):
            y = y1 + i * third_h
            line = self.canvas.create_line(x1, y, x2, y, fill="blue", dash=(2, 2))
            self.grid_lines.append(line)

    def on_mouse_down(self, event):
        if not self.image:
            return

        if self.crop_rect:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            if self.is_on_edge(event.x, event.y, x1, y1, x2, y2):
                self.resizing = True
                self.start_x, self.start_y = event.x, event.y
                return
            elif x1 < event.x < x2 and y1 < event.y < y2:
                self.dragging = True
                self.drag_offset_x = event.x - x1
                self.drag_offset_y = event.y - y1
                return

        self.start_x, self.start_y = event.x, event.y
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            for line in self.grid_lines:
                self.canvas.delete(line)
        self.rect_id = self.canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="red", width=2)
        self.crop_rect = self.rect_id

    def is_on_edge(self, x, y, x1, y1, x2, y2, edge_size=8):
        if abs(x - x1) <= edge_size or abs(x - x2) <= edge_size:
            if y1 - edge_size <= y <= y2 + edge_size:
                return True
        if abs(y - y1) <= edge_size or abs(y - y2) <= edge_size:
            if x1 - edge_size <= x <= x2 + edge_size:
                return True
        return False

    def on_mouse_move(self, event):
        if not self.image or not self.crop_rect:
            return
        if self.dragging:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            width = x2 - x1
            height = y2 - y1
            new_x1 = event.x - self.drag_offset_x
            new_y1 = event.y - self.drag_offset_y
            new_x2 = new_x1 + width
            new_y2 = new_y1 + height

            new_x1 = max(0, min(new_x1, self.canvas_size - width))
            new_y1 = max(0, min(new_y1, self.canvas_size - height))
            new_x2 = new_x1 + width
            new_y2 = new_y1 + height

            self.canvas.coords(self.crop_rect, new_x1, new_y1, new_x2, new_y2)
            self.draw_crop_grid()

        elif self.resizing:
            x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
            dx = event.x - self.start_x
            dy = event.y - self.start_y
            new_x2 = x2 + dx
            new_y2 = y2 + dy

            if self.fixed_aspect:
                width = new_x2 - x1
                height = width / self.aspect_ratio
                new_y2 = y1 + height
            else:
                if new_x2 < x1 + self.min_crop_size:
                    new_x2 = x1 + self.min_crop_size
                if new_y2 < y1 + self.min_crop_size:
                    new_y2 = y1 + self.min_crop_size

            new_x2 = min(new_x2, self.canvas_size)
            new_y2 = min(new_y2, self.canvas_size)

            self.canvas.coords(self.crop_rect, x1, y1, new_x2, new_y2)
            self.draw_crop_grid()
            self.start_x, self.start_y = event.x, event.y
        else:
            if self.fixed_aspect:
                dx = event.x - self.start_x
                dy = dx / self.aspect_ratio
                end_x = self.start_x + dx
                end_y = self.start_y + dy
                self.canvas.coords(self.crop_rect, self.start_x, self.start_y, end_x, end_y)
            else:
                self.canvas.coords(self.crop_rect, self.start_x, self.start_y, event.x, event.y)
            self.draw_crop_grid()

    def on_mouse_up(self, event):
        self.dragging = False
        self.resizing = False

    def on_right_click(self, event):
        self.delete_crop()

    def delete_crop(self):
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            self.crop_rect = None
        for line in self.grid_lines:
            self.canvas.delete(line)
        self.grid_lines.clear()

    def crop_and_add(self):
        if not self.crop_rect or not self.image:
            messagebox.showwarning("Warning", "Load image and select crop area first.")
            return

        x1, y1, x2, y2 = self.canvas.coords(self.crop_rect)
        img_w, img_h = self.image.size
        scale_x = img_w / self.tk_img.width()
        scale_y = img_h / self.tk_img.height()
        img_offset_x = (self.canvas_size - self.tk_img.width()) // 2
        img_offset_y = (self.canvas_size - self.tk_img.height()) // 2
        real_x1 = int((x1 - img_offset_x) * scale_x)
        real_y1 = int((y1 - img_offset_y) * scale_y)
        real_x2 = int((x2 - img_offset_x) * scale_x)
        real_y2 = int((y2 - img_offset_y) * scale_y)
        real_x1 = max(0, min(real_x1, img_w))
        real_y1 = max(0, min(real_y1, img_h))
        real_x2 = max(0, min(real_x2, img_w))
        real_y2 = max(0, min(real_y2, img_h))
        if real_x2 <= real_x1 or real_y2 <= real_y1:
            messagebox.showwarning("Warning", "Invalid crop area.")
            return

        cropped = self.image.crop((real_x1, real_y1, real_x2, real_y2))
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        cropped.save(temp_file.name)
        temp_file.close()
        self.cropped_images.append({"image": cropped, "path": temp_file.name})
        self.update_preview()

    def update_preview(self):
        for widget in self.preview_frame.winfo_children():
            widget.destroy()

        for idx, data in enumerate(self.cropped_images):
            frame = Frame(self.preview_frame)
            frame.pack(side=LEFT, padx=4, pady=4)

            thumb = data["image"].copy()
            thumb.thumbnail((80, 80))
            tk_thumb = ImageTk.PhotoImage(thumb)

            lbl = Label(frame, image=tk_thumb)
            lbl.image = tk_thumb
            lbl.pack()

            btn = Button(frame, text="Delete", command=lambda i=idx: self.delete_cropped_image(i), font=("Arial", 8))
            btn.pack(pady=2)

    def delete_cropped_image(self, index):
        if 0 <= index < len(self.cropped_images):
            del self.cropped_images[index]
            self.update_preview()

    def open_export_form(self):
        if not self.cropped_images:
            messagebox.showwarning("Warning", "No cropped images to export.")
            return

        self.export_win = Toplevel(self.root)
        self.export_win.title("Export to PDF")

        Label(self.export_win, text="Passport Width (mm):").grid(row=0, column=0, sticky=E)
        self.passport_width_var = DoubleVar(value=40)
        Entry(self.export_win, textvariable=self.passport_width_var).grid(row=0, column=1)

        Label(self.export_win, text="Passport Height (mm):").grid(row=1, column=0, sticky=E)
        self.passport_height_var = DoubleVar(value=50)
        Entry(self.export_win, textvariable=self.passport_height_var).grid(row=1, column=1)

        Label(self.export_win, text="Images per row (0=auto):").grid(row=2, column=0, sticky=E)
        self.images_per_row_var = IntVar(value=0)
        Entry(self.export_win, textvariable=self.images_per_row_var).grid(row=2, column=1)

        Label(self.export_win, text="Images per column (0=auto):").grid(row=3, column=0, sticky=E)
        self.images_per_col_var = IntVar(value=0)
        Entry(self.export_win, textvariable=self.images_per_col_var).grid(row=3, column=1)

        Button(self.export_win, text="Export PDF", command=self.export_pdf_from_form).grid(row=4, column=0, columnspan=2, pady=10)

    def export_pdf_from_form(self):
        width_mm = self.passport_width_var.get()
        height_mm = self.passport_height_var.get()
        margin_mm = 5

        if width_mm <= 0 or height_mm <= 0:
            messagebox.showerror("Error", "Passport size must be positive numbers.")
            return

        width_pt = width_mm * MM_TO_POINTS
        height_pt = height_mm * MM_TO_POINTS
        margin_pt = margin_mm * MM_TO_POINTS

        file = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not file:
            return

        images_per_row = self.images_per_row_var.get()
        images_per_col = self.images_per_col_var.get()
        page_width, page_height = A4

        if images_per_row <= 0:
            images_per_row = int((page_width + margin_pt) // (width_pt + margin_pt))
        if images_per_col <= 0:
            images_per_col = int((page_height + margin_pt) // (height_pt + margin_pt))

        max_per_page = images_per_row * images_per_col
        c = pdfcanvas.Canvas(file, pagesize=A4)

        for i, data in enumerate(self.cropped_images):
            page_index = i // max_per_page
            pos_index = i % max_per_page
            if pos_index == 0 and i > 0:
                c.showPage()

            col = pos_index % images_per_row
            row = pos_index // images_per_row

            x = col * (width_pt + margin_pt) + margin_pt / 2
            y = page_height - (row + 1) * (height_pt + margin_pt) + margin_pt / 2

            c.drawImage(data['path'], x, y, width=width_pt, height=height_pt)

        c.save()
        messagebox.showinfo("Exported", f"PDF saved to:\n{file}")
        self.export_win.destroy()


if __name__ == "__main__":
    root = Tk()
    root.title("Passport Image Cropper")
    app = ImageCropperApp(root)
    root.mainloop()
