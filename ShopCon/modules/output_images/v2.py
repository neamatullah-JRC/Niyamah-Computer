import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox
from PIL import Image, ImageTk, ImageDraw
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.units import cm
import os

PASSPORT_SIZE = (413, 531)  # 3.5x4.5 cm at 300 DPI
STAMP_SIZE = (236, 295)     # 2x2.5 cm at 300 DPI
SERIAL_SMALL = (150, 150)
ASPECT_RATIO = PASSPORT_SIZE[0] / PASSPORT_SIZE[1]

OUTPUT_DIR = "output_previews"
os.makedirs(OUTPUT_DIR, exist_ok=True)

class ImageCropApp:
    def __init__(self, master):
        self.master = master
       # self.master.title("Passport & Stamp Image Processor")

        self.bg_color = (255, 255, 255)  # Default white
        self.image = None
        self.tk_img = None
        self.crop_rect = None
        self.start_x = self.start_y = 0
        self.rect_id = None
        self.grid_lines = []

        self.serial_counter = 1
        self.dragging = False
        self.drag_start_x = 0
        self.drag_start_y = 0
        self.setup_ui()

    def setup_ui(self):
        btn_frame = tk.Frame(self.master)
        btn_frame.pack()

        tk.Button(btn_frame, text="Select Image", command=self.load_image).grid(row=0, column=0, padx=5)
        tk.Button(btn_frame, text="Choose Background", command=self.choose_bg_color).grid(row=0, column=1, padx=5)

        self.canvas = tk.Canvas(self.master, width=600, height=600, bg="gray")
        self.canvas.pack()

        self.canvas.bind("<ButtonPress-1>", self.start_crop)
        self.canvas.bind("<B1-Motion>", self.draw_crop_rect)
        self.canvas.bind("<ButtonRelease-1>", self.finish_crop)
        self.canvas.bind("<ButtonPress-1>", self.on_mouse_down)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_mouse_up)
  def on_mouse_down(self, event):
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

        if self.rect_id is None:
            # Start new crop
            self.start_x = x
            self.start_y = y
            self.rect_id = self.canvas.create_rectangle(x, y, x, y, outline="red")
            self.dragging = False
        else:
            # Check if click inside existing rect to start dragging
            x0, y0, x1, y1 = self.canvas.coords(self.rect_id)
            if x0 <= x <= x1 and y0 <= y <= y1:
                self.dragging = True
                self.drag_start_x = x
                self.drag_start_y = y
            else:
                # Click outside rect = start new crop
                self.canvas.delete(self.rect_id)
                self.rect_id = self.canvas.create_rectangle(x, y, x, y, outline="red")
                self.start_x = x
                self.start_y = y
                self.dragging = False

    def on_mouse_move(self, event):
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)

        if self.dragging:
            # Move the rect by the delta, keeping size and aspect ratio
            x0, y0, x1, y1 = self.canvas.coords(self.rect_id)
            dx = x - self.drag_start_x
            dy = y - self.drag_start_y

            # New coordinates after moving, keep same width and height
            new_x0 = x0 + dx
            new_y0 = y0 + dy
            new_x1 = x1 + dx
            new_y1 = y1 + dy

            # Keep rect inside canvas boundaries
            canvas_w = self.canvas.winfo_width()
            canvas_h = self.canvas.winfo_height()
            rect_w = x1 - x0
            rect_h = y1 - y0

            if new_x0 < 0:
                new_x0 = 0
                new_x1 = rect_w
            if new_y0 < 0:
                new_y0 = 0
                new_y1 = rect_h
            if new_x1 > canvas_w:
                new_x1 = canvas_w
                new_x0 = canvas_w - rect_w
            if new_y1 > canvas_h:
                new_y1 = canvas_h
                new_y0 = canvas_h - rect_h

            self.canvas.coords(self.rect_id, new_x0, new_y0, new_x1, new_y1)

            # Update drag start for smooth dragging
            self.drag_start_x = x
            self.drag_start_y = y

        else:
            # Drawing new crop rectangle with fixed aspect ratio
            dx = x - self.start_x
            dy = dx / ASPECT_RATIO

            if (y - self.start_y) < 0:
                dy = -abs(dy)

            self.canvas.coords(self.rect_id, self.start_x, self.start_y, self.start_x + dx, self.start_y + dy)

    def on_mouse_up(self, event):
        if self.rect_id:
            # Finished drag or drawing, so reset dragging flag
            self.dragging = False
    def load_image(self):
        file_path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png")])
        if not file_path:
            return

        self.image = Image.open(file_path).convert("RGB")
        self.tk_img = ImageTk.PhotoImage(self.image.resize((600, int(self.image.height * 600 / self.image.width))))
        self.canvas.config(width=self.tk_img.width(), height=self.tk_img.height())
        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_img)
        self.crop_rect = None

    def choose_bg_color(self):
        color = colorchooser.askcolor(title="Choose background color")
        if color[0]:
            self.bg_color = tuple(map(int, color[0]))

    def draw_crop_grid(self, x0, y0, x1, y1):
        # Remove old grid lines
        for line_id in self.grid_lines:
            self.canvas.delete(line_id)
        self.grid_lines.clear()

        rows = 3
        cols = 3
        dx = (x1 - x0) / cols
        dy = (y1 - y0) / rows

        for i in range(1, cols):
            line = self.canvas.create_line(x0 + i*dx, y0, x0 + i*dx, y1, fill="lightgray")
            self.grid_lines.append(line)
        for i in range(1, rows):
            line = self.canvas.create_line(x0, y0 + i*dy, x1, y0 + i*dy, fill="lightgray")
            self.grid_lines.append(line)

    def start_crop(self, event):
        self.start_x = self.canvas.canvasx(event.x)
        self.start_y = self.canvas.canvasy(event.y)
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline="red")

    def draw_crop_rect(self, event):
        cur_x = self.canvas.canvasx(event.x)
        cur_y = self.canvas.canvasy(event.y)

        # Maintain fixed aspect ratio
        dx = cur_x - self.start_x
        dy = dx / ASPECT_RATIO

        if (cur_y - self.start_y) < 0:
            dy = -abs(dy)

        x1 = self.start_x + dx
        y1 = self.start_y + dy

        self.canvas.coords(self.rect_id, self.start_x, self.start_y, x1, y1)
        self.draw_crop_grid(self.start_x, self.start_y, x1, y1)

    def finish_crop(self, event):
        if not self.image:
            return

        x0, y0, x1, y1 = map(int, self.canvas.coords(self.rect_id))
        if x1 - x0 <= 0 or y1 - y0 <= 0:
            messagebox.showerror("Error", "Invalid crop area")
            return

        scale = self.image.width / self.tk_img.width()
        crop_box = [int(x * scale) for x in (x0, y0, x1, y1)]
        cropped = self.image.crop(crop_box)

        self.show_preview_layout(cropped)

    def show_preview_layout(self, cropped):
        layout_width = (PASSPORT_SIZE[0]*4 + STAMP_SIZE[0]*4 + SERIAL_SMALL[0])
        layout_height = max(PASSPORT_SIZE[1], STAMP_SIZE[1], SERIAL_SMALL[1])

        layout = Image.new("RGB", (layout_width, layout_height), self.bg_color)

        passport = cropped.resize(PASSPORT_SIZE)
        for i in range(4):
            layout.paste(passport, (i * PASSPORT_SIZE[0], 0))

        stamp = cropped.resize(STAMP_SIZE)
        x_offset = PASSPORT_SIZE[0]*4
        for i in range(4):
            layout.paste(stamp, (x_offset + i * STAMP_SIZE[0], 0))

        serial_img = cropped.resize(SERIAL_SMALL)
        draw = ImageDraw.Draw(serial_img)
        draw.text((5, 5), f"#{self.serial_counter}", fill="black")
        layout.paste(serial_img, (layout_width - SERIAL_SMALL[0], 0))

        save_path = os.path.join(OUTPUT_DIR, f"layout_{self.serial_counter}.jpg")
        layout.save(save_path)
        self.serial_counter += 1

        self.show_final_preview(save_path)

    def show_final_preview(self, path):
        preview_win = tk.Toplevel(self.master)
        preview_win.title("Final Layout Preview")

        img = Image.open(path)
        img.thumbnail((900, 600))
        tk_img = ImageTk.PhotoImage(img)
        panel = tk.Label(preview_win, image=tk_img)
        panel.image = tk_img
        panel.pack()

        tk.Button(preview_win, text="Export as PDF", command=lambda: self.export_pdf(path)).pack(pady=5)

    def export_pdf(self, img_path):
        save_path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not save_path:
            return

        img = Image.open(img_path)
        w, h = img.size
        pdf = pdf_canvas.Canvas(save_path, pagesize=(w * 0.08, h * 0.08))
        pdf.drawInlineImage(img_path, 0, 0, width=w * 0.08, height=h * 0.08)
        pdf.save()
        messagebox.showinfo("Success", f"PDF saved to {save_path}")

if __name__ == "__main__":
    root = tk.Tk()
    app = ImageCropApp(root)
    root.mainloop()
