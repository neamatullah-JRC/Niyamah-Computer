import os
import tempfile
from tkinter import *
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as pdf_canvas

class PassportPhotoApp:
    def __init__(self, master):
        self.master = master
       # master.title("Passport Photo App")
        self.canvas_size = 400

        self.image = None
        self.tk_img = None
        self.images = []
        self.current_index = 0
        self.crop_rect = None
        self.start_x = None
        self.start_y = None

        self.cropped_images = []

        self.canvas = Canvas(master, width=self.canvas_size, height=self.canvas_size, bg='gray')
        self.canvas.grid(row=0, column=0, columnspan=4, padx=10, pady=10)
        self.canvas.bind("<ButtonPress-1>", self.start_crop)
        self.canvas.bind("<B1-Motion>", self.draw_crop)

        Button(master, text="Load Images", command=self.load_image).grid(row=1, column=0, sticky=W+E)
        Button(master, text="Crop & Add", command=self.crop_and_add).grid(row=1, column=1, sticky=W+E)
        Button(master, text="Delete Crop", command=self.delete_crop).grid(row=1, column=2, sticky=W+E)
        Button(master, text="Export PDF", command=self.export_pdf).grid(row=1, column=3, sticky=W+E)

        self.preview_frame = Frame(master)
        self.preview_frame.grid(row=2, column=0, columnspan=4, padx=10, pady=10)

    def load_image(self):
        paths = filedialog.askopenfilenames(filetypes=[("Image files", "*.jpg *.jpeg *.png")])
        if not paths:
            return
        self.images = []
        self.current_index = 0
        for path in paths:
            img = Image.open(path).convert("RGB")
            self.images.append(img)
        self.show_current_image()
        self.delete_crop()

    def show_current_image(self):
        self.image = self.images[self.current_index]
        self.display_image()

    def display_image(self):
        self.tk_img = ImageTk.PhotoImage(self.image.resize((self.canvas_size, self.canvas_size), Image.LANCZOS))
        self.canvas.create_image(self.canvas_size//2, self.canvas_size//2, image=self.tk_img)

    def start_crop(self, event):
        self.start_x = event.x
        self.start_y = event.y
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
        self.crop_rect = self.canvas.create_rectangle(self.start_x, self.start_y, self.start_x, self.start_y, outline="red")

    def draw_crop(self, event):
        self.canvas.coords(self.crop_rect, self.start_x, self.start_y, event.x, event.y)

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
        img_id = f"IMG_{len(self.cropped_images)+1}"
        self.cropped_images.append({"image": cropped, "path": temp_file.name, "id": img_id})
        self.update_preview()

    def delete_crop(self):
        if self.crop_rect:
            self.canvas.delete(self.crop_rect)
            self.crop_rect = None

    def delete_cropped_image(self, index):
        os.remove(self.cropped_images[index]["path"])
        del self.cropped_images[index]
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

            Label(frame, text=data["id"], font=("Arial", 8)).pack()
            Button(frame, text="Delete", command=lambda i=idx: self.delete_cropped_image(i), font=("Arial", 8)).pack(pady=2)

    def export_pdf(self):
        if not self.cropped_images:
            messagebox.showwarning("Warning", "No cropped images to export.")
            return

        file_path = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not file_path:
            return

        pdf = pdf_canvas.Canvas(file_path, pagesize=A4)
        x, y = 50, 750
        for data in self.cropped_images:
            img = data["image"].copy()
            temp_path = tempfile.mktemp(suffix=".jpg")
            img.save(temp_path, "JPEG")
            pdf.drawImage(temp_path, x, y, width=100, height=100)
            pdf.drawString(x, y - 10, data["id"])
            x += 120
            if x > 450:
                x = 50
                y -= 140
                if y < 100:
                    pdf.showPage()
                    y = 750
        pdf.save()
        messagebox.showinfo("Success", f"PDF saved to: {file_path}")

if __name__ == "__main__":
    root = Tk()
    app = PassportPhotoApp(root)
    root.mainloop()
