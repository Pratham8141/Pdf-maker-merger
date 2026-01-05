import os
import tempfile
from tkinter import *
from tkinter import ttk, filedialog, messagebox, colorchooser
from PIL import Image, ImageTk, ImageDraw
from fpdf import FPDF
import cv2
from PyPDF2 import PdfMerger, PdfReader, PdfWriter
import fitz  # PyMuPDF for fast PDF preview
import threading

# Main window setup
root = Tk()
root.title("PDF Maker Pro")
root.geometry("1200x800")
root.state('zoomed')

style = ttk.Style(root)
theme_mode = StringVar(value="Light")

selected_images = []
image_thumbnails = []
recent_files = []
status_message = StringVar(value="Ready")

gallery_frame = None
merge_frame = None
split_frame = None
camera_frame = None
pdf_viewer_frame = None
annotate_frame = None

main_area = None
sig_image = None   # For signature

def set_theme(mode):
    if mode == "Dark":
        root.configure(bg="#222")
        style.theme_use('clam')
        style.configure('.', background="#333", foreground="#eee")
        style.configure('TButton', background="#444", foreground="#ddd")
        style.configure('TLabel', background="#333", foreground="#eee")
    else:
        root.configure(bg="#e1eaff")
        style.theme_use('default')
        style.configure('.', background="#f8f8fa", foreground="#333")
        style.configure('TButton', background="#eaecfa", foreground="#333")
        style.configure('TLabel', background="#f8f8fa", foreground="#333")

def update_status(msg):
    status_message.set(msg)
    root.update_idletasks()

def clear_main_area():
    for widget in main_area.winfo_children():
        widget.destroy()

def resize_image(path, size=(600, 800)):
    img = Image.open(path)
    img = img.resize(size, Image.Resampling.LANCZOS)
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
    img.save(temp_file.name)
    return temp_file.name

def save_pdf(compress=False, password=None):
    if not selected_images:
        messagebox.showwarning("No Images", "Add at least one image before saving PDF.")
        return
    file_path = filedialog.asksaveasfilename(defaultextension=".pdf",
                                             filetypes=[("PDF files", "*.pdf")])
    if not file_path:
        return
    pdf = FPDF(unit="pt")
    for img in selected_images:
        image = Image.open(img)
        if compress:
            image = image.convert("RGB")
            image.save(img, quality=40, optimize=True)
        width, height = image.size
        pdf.add_page(format=(width, height))
        pdf.image(img, 0, 0, width, height)
    pdf.output(file_path)
    if password:
        # Add password with PyPDF2
        reader = PdfReader(file_path)
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.encrypt(password)
        with open(file_path, "wb") as f:
            writer.write(f)
    add_to_recent(file_path)
    messagebox.showinfo("Success", f"PDF saved to {file_path}")
    update_status(f"Saved: {file_path}")

def save_pdf_dialog():
    save_dialog = Toplevel(root)
    save_dialog.title("Save Options")
    save_dialog.transient(root)
    save_dialog.resizable(False, False)
    save_dialog.grab_set()
    
    Label(save_dialog, text="PDF Options").pack(padx=10, pady=10)
    pass_var = StringVar()
    compress_var = BooleanVar()
    Entry(save_dialog, textvariable=pass_var, show="*").pack(padx=20, pady=5)
    Label(save_dialog, text="Password Protect (optional)").pack()
    Checkbutton(save_dialog, text="Compress Images (smaller file)", variable=compress_var).pack(pady=5)
    def confirm():
        save_pdf(compress=compress_var.get(), password=pass_var.get() or None)
        save_dialog.destroy()
    Button(save_dialog, text="Save", command=confirm, bg="#0a84ff", fg="white").pack(pady=10)
    Button(save_dialog, text="Cancel", command=save_dialog.destroy).pack()
    save_dialog.wait_window()

def add_image():
    files = filedialog.askopenfilenames(filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp")])
    if files:
        for file in files:
            resized = resize_image(file)
            selected_images.append(resized)
        update_image_gallery()

def remove_image(index):
    if 0 <= index < len(selected_images):
        del selected_images[index]
        del image_thumbnails[index]
        update_image_gallery()

def reorder_image(index, direction):
    if direction == "left" and index > 0:
        selected_images[index-1], selected_images[index] = selected_images[index], selected_images[index-1]
    elif direction == "right" and index < len(selected_images)-1:
        selected_images[index+1], selected_images[index] = selected_images[index], selected_images[index+1]
    update_image_gallery()

def gallery_context_menu(event, idx):
    menu = Menu(root, tearoff=0)
    menu.add_command(label="Remove", command=lambda: remove_image(idx))
    menu.add_command(label="Annotate", command=lambda: annotate_image(idx))
    if idx > 0:
        menu.add_command(label="Move Left", command=lambda: reorder_image(idx, "left"))
    if idx < len(selected_images)-1:
        menu.add_command(label="Move Right", command=lambda: reorder_image(idx, "right"))
    menu.tk_popup(event.x_root, event.y_root)

def update_image_gallery():
    clear_main_area()
    global gallery_frame
    gallery_frame = Frame(main_area, bg="#ffffff")
    gallery_frame.pack(expand=True, fill=BOTH)
    image_thumbnails.clear()
    for idx, img_path in enumerate(selected_images):
        try:
            img = Image.open(img_path)
            img = img.resize((150, 150))
            photo = ImageTk.PhotoImage(img)
            image_thumbnails.append(photo)
            frame = Frame(gallery_frame, bg="#ffffff", highlightbackground="#333", highlightthickness=1)
            frame.grid(row=idx // 5, column=idx % 5, padx=10, pady=10)
            panel = Label(frame, image=photo, bg="#ffffff")
            panel.image = photo
            panel.pack()
            del_btn = Button(frame, text="❌", command=lambda i=idx: remove_image(i), bg="red", fg="white")
            del_btn.pack(side=LEFT, pady=5)
            ann_btn = Button(frame, text="✏️", command=lambda i=idx: annotate_image(i))
            ann_btn.pack(side=RIGHT, pady=5)
            panel.bind("<Button-3>", lambda e, i=idx: gallery_context_menu(e, i))
        except Exception as e:
            print(f"Error loading image {img_path}: {e}")

def annotate_image(idx):
    clear_main_area()
    global annotate_frame
    img_path = selected_images[idx]
    img = Image.open(img_path)
    annotate_frame = Frame(main_area, bg="#999")
    annotate_frame.pack(expand=True, fill=BOTH)
    canvas = Canvas(annotate_frame, width=img.width, height=img.height)
    canvas.pack()
    img = img.convert("RGBA")
    imgtk = ImageTk.PhotoImage(img)
    canvas.create_image(0, 0, anchor=NW, image=imgtk)
    last_x = last_y = None
    draw = ImageDraw.Draw(img)
    def start_draw(event):
        nonlocal last_x, last_y
        last_x, last_y = event.x, event.y
    def draw_line(event):
        nonlocal last_x, last_y
        if last_x is not None and last_y is not None:
            canvas.create_line(last_x, last_y, event.x, event.y, width=3, fill="red")
            draw.line([last_x, last_y, event.x, event.y], fill="red", width=3)
        last_x, last_y = event.x, event.y
    def stop_draw(event):
        nonlocal last_x, last_y
        last_x, last_y = None, None
    def save_annot():
        out = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
        img.save(out.name)
        selected_images[idx] = out.name
        update_image_gallery()
    canvas.bind("<Button-1>", start_draw)
    canvas.bind("<B1-Motion>", draw_line)
    canvas.bind("<ButtonRelease-1>", stop_draw)
    Button(annotate_frame, text="Save Annotation", command=save_annot).pack(pady=10)
    Button(annotate_frame, text="Cancel", command=update_image_gallery).pack()

def add_to_recent(filepath):
    if filepath not in recent_files:
        recent_files.insert(0, filepath)
        if len(recent_files) > 5:
            recent_files.pop()

def show_merge():
    clear_main_area()
    global merge_frame
    pdf_list = []
    merge_frame = Frame(main_area, bg="#f5f5f5")
    merge_frame.pack(expand=True, fill=BOTH)
    list_frame = Frame(merge_frame, bg="#f5f5f5")
    list_frame.pack(expand=True, fill=BOTH, padx=20, pady=10)
    btn_frame = Frame(merge_frame, bg="#f5f5f5")
    btn_frame.pack(fill=X, pady=10)
    def update_pdf_display():
        for widget in list_frame.winfo_children():
            widget.destroy()
        for idx, file in enumerate(pdf_list):
            Label(list_frame, text=os.path.basename(file), font=("Helvetica", 12), bg="#ffffff",
                  relief=RIDGE, anchor="w", padx=10, pady=5, width=60).pack(pady=5)
    def add_more_pdfs():
        files = filedialog.askopenfilenames(filetypes=[("PDF files", "*.pdf")])
        if files:
            pdf_list.extend(files)
            update_pdf_display()
    def confirm_merge():
        if not pdf_list:
            messagebox.showwarning("No PDFs", "Please add at least one PDF to merge.")
            return
        password = simpledialog.askstring("Password", "Set password for merged PDF (optional):", show='*')
        output_file = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not output_file:
            return
        merger = PdfMerger()
        for pdf in pdf_list:
            merger.append(pdf)
        if password:
            writer = PdfWriter()
            merger.write(output_file)
            reader = PdfReader(output_file)
            for page in reader.pages:
                writer.add_page(page)
            writer.encrypt(password)
            with open(output_file, "wb") as f:
                writer.write(f)
        else:
            merger.write(output_file)
        merger.close()
        add_to_recent(output_file)
        messagebox.showinfo("Success", f"Merged PDF saved to:\n{output_file}")
        update_status(f"Merged: {output_file}")
    Button(btn_frame, text="➕ Add PDFs", command=add_more_pdfs, bg="#007aff", fg="white",
           font=("Helvetica", 12), padx=20, pady=10).pack(side=LEFT, padx=20)
    Button(btn_frame, text="✔ Merge PDFs", command=confirm_merge, bg="#34c759", fg="white",
           font=("Helvetica", 12), padx=20, pady=10).pack(side=RIGHT, padx=20)
    add_more_pdfs()

def show_split():
    clear_main_area()
    global split_frame
    split_frame = Frame(main_area, bg="#ffeeef")
    split_frame.pack(expand=True, fill=BOTH)
    def start_split():
        file = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if not file:
            return
        output_dir = filedialog.askdirectory(title="Select Output Folder")
        if not output_dir:
            return
        reader = PdfReader(file)
        for i, page in enumerate(reader.pages):
            writer = PdfWriter()
            writer.add_page(page)
            with open(os.path.join(output_dir, f"page_{i+1}.pdf"), 'wb') as f:
                writer.write(f)
        add_to_recent(file)
        messagebox.showinfo("Success", "PDF split successfully")
    Button(split_frame, text="Select PDF to Split", command=start_split, bg="#ff3b30", fg="white",
           font=("Helvetica", 16), padx=30, pady=30).pack(pady=100)

def click_photo():
    clear_main_area()
    global camera_frame
    camera_frame = Frame(main_area, bg="black")
    camera_frame.pack(expand=True, fill=BOTH)
    video_label = Label(camera_frame, bg="black")
    video_label.pack(expand=True, fill=BOTH)
    btn_frame = Frame(camera_frame, bg="black")
    btn_frame.pack(side=BOTTOM, pady=10)
    cap = cv2.VideoCapture(0)
    def close_camera():
        if cap.isOpened():
            cap.release()
        update_image_gallery()
    def show_preview(img_path):
        preview = Toplevel(root)
        preview.title("Confirm Image")
        img = Image.open(img_path)
        img = img.resize((400, 400))
        photo = ImageTk.PhotoImage(img)
        label = Label(preview, image=photo)
        label.image = photo
        label.pack(pady=10)
        btn_frame2 = Frame(preview)
        btn_frame2.pack(pady=10)
        def accept():
            resized_path = resize_image(img_path)
            selected_images.append(resized_path)
            preview.destroy()
            update_image_gallery()
            close_camera()
        def reject():
            os.remove(img_path)
            preview.destroy()
        Button(btn_frame2, text="✔ Keep", command=accept, bg="#34c759", fg="white",
               font=("Helvetica", 12, "bold"), relief=RAISED, bd=3).pack(side=LEFT, padx=20)
        Button(btn_frame2, text="✖ Discard", command=reject, bg="red", fg="white",
               font=("Helvetica", 12, "bold"), relief=RAISED, bd=3).pack(side=RIGHT, padx=20)
    def capture():
        ret, frame = cap.read()
        if ret:
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
            cv2.imwrite(temp_file.name, frame)
            show_preview(temp_file.name)
    capture_btn_canvas = Canvas(btn_frame, width=70, height=70, bg="black", highlightthickness=0)
    capture_btn_canvas.pack(side=LEFT, padx=20)
    capture_btn_canvas.create_oval(10, 10, 60, 60, fill="white", outline="#dddddd", width=4)
    capture_btn_canvas.bind("<Button-1>", lambda e: capture())
    close_btn = Button(btn_frame, text="❌ Close", command=close_camera, bg="red", fg="white")
    close_btn.pack(side=RIGHT, padx=20)
    def update_frame():
        ret, frame = cap.read()
        if ret:
            cv2image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(cv2image)
            imgtk = ImageTk.PhotoImage(image=img)
            video_label.imgtk = imgtk
            video_label.configure(image=imgtk)
        if camera_frame.winfo_exists():
            video_label.after(10, update_frame)
        else:
            if cap.isOpened():
                cap.release()
            cv2.destroyAllWindows()
    root.after(10, update_frame)

def show_pdf_viewer():
    clear_main_area()
    global pdf_viewer_frame
    pdf_viewer_frame = Frame(main_area, bg="#eee")
    pdf_viewer_frame.pack(expand=True, fill=BOTH)
    file = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
    if not file:
        return
    doc = fitz.open(file)
    canvas = Canvas(pdf_viewer_frame, bg="#fff", scrollregion=(0, 0, 900, doc.page_count*900))
    canvas.pack(fill=BOTH, expand=True)
    img_refs = []
    for idx, page in enumerate(doc):
        pix = page.get_pixmap(matrix=fitz.Matrix(1,1))
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        imgtk = ImageTk.PhotoImage(img)
        canvas.create_image(10, idx*900+20, anchor=NW, image=imgtk)
        img_refs.append(imgtk)
    scrollbar = Scrollbar(pdf_viewer_frame, command=canvas.yview)
    scrollbar.pack(side=RIGHT, fill=Y)
    canvas.config(yscrollcommand=scrollbar.set)

def create_digital_signature():
    sig_win = Toplevel(root)
    sig_win.title("Create Digital Signature")
    c = Canvas(sig_win, width=300, height=100, bg="white")
    c.pack()
    prev = []
    def start(event): prev.clear(); prev.extend((event.x, event.y))
    def draw(event): c.create_line(prev[0], prev[1], event.x, event.y, width=3, fill="black"); prev[0], prev[1] = event.x, event.y
    c.bind("<ButtonPress-1>", start)
    c.bind("<B1-Motion>", draw)
    def save_sig():
        global sig_image
        c.postscript(file="sig.ps")
        img = Image.open("sig.ps")
        sig_image = img
        os.remove("sig.ps")
        sig_win.destroy()
    Button(sig_win, text="Save Signature", command=save_sig).pack()
    Button(sig_win, text="Cancel", command=sig_win.destroy).pack()

def drag_and_drop(event):
    files = root.tk.splitlist(event.data)
    for file in files:
        ext = os.path.splitext(file)[-1].lower()
        if ext in [".png", ".jpg", ".jpeg", ".bmp"]:
            resized = resize_image(file)
            selected_images.append(resized)
        elif ext == ".pdf":
            add_to_recent(file)
    update_image_gallery()

# --- GUI Layout Setup ---
top_bar = Frame(root, bg="#21286d", height=60)
top_bar.pack(fill=X)

menu_bar = Menu(root)
file_menu = Menu(menu_bar, tearoff=0)
file_menu.add_command(label="New", command=lambda: selected_images.clear() or update_image_gallery())
file_menu.add_command(label="Open PDF", command=show_pdf_viewer)
file_menu.add_command(label="Save", command=save_pdf_dialog)
file_menu.add_separator()
file_menu.add_command(label="Exit", command=root.destroy)
menu_bar.add_cascade(label="File", menu=file_menu)

tools_menu = Menu(menu_bar, tearoff=0)
tools_menu.add_command(label="Merge PDFs", command=show_merge)
tools_menu.add_command(label="Split PDF", command=show_split)
tools_menu.add_command(label="Camera", command=click_photo)
tools_menu.add_command(label="Digital Signature", command=create_digital_signature)
menu_bar.add_cascade(label="Tools", menu=tools_menu)

settings_menu = Menu(menu_bar, tearoff=0)
settings_menu.add_radiobutton(label="Light Mode", variable=theme_mode, value="Light", command=lambda:set_theme("Light"))
settings_menu.add_radiobutton(label="Dark Mode", variable=theme_mode, value="Dark", command=lambda:set_theme("Dark"))
menu_bar.add_cascade(label="Settings", menu=settings_menu)

recent_menu = Menu(menu_bar, tearoff=0)
def update_recent_menu():
    recent_menu.delete(0, END)
    for path in recent_files:
        recent_menu.add_command(label=os.path.basename(path), command=lambda p=path: os.startfile(p))
update_recent_menu()
menu_bar.add_cascade(label="Recent", menu=recent_menu)

root.config(menu=menu_bar)

welcome_label = Label(top_bar, text="PDF Maker Pro", font=("Helvetica", 22, "bold"), bg="#21286d", fg="white")
welcome_label.pack(side=LEFT, padx=20)

status_bar = Label(root, textvariable=status_message, anchor=W, bg="#29304d", fg="#aaa", font=("Helvetica", 10))
status_bar.pack(fill=X, side=BOTTOM)

main_area = Frame(root, bg="#f8f8fa")
main_area.pack(expand=True, fill=BOTH)

bottom_bar = Frame(root, bg="#e1eaff", height=80)
bottom_bar.pack(fill=X, side=BOTTOM)

add_img_btn = Button(bottom_bar, text="➕ Add Image", command=add_image, bg="#0a84ff", fg="white", padx=20, pady=10)
add_img_btn.pack(side=LEFT, padx=40, pady=20)
click_img_btn = Button(bottom_bar, text="📷 Click Photo", command=click_photo, bg="#34c759", fg="white", padx=20, pady=10)
click_img_btn.pack(side=LEFT, padx=20, pady=20)
merge_btn = Button(bottom_bar, text="🔀 Merge PDFs", command=show_merge, bg="#ed774d", fg="white", padx=20, pady=10)
merge_btn.pack(side=LEFT, padx=20, pady=20)
split_btn = Button(bottom_bar, text="🧩 Split PDF", command=show_split, bg="#ac3ff4", fg="white", padx=20, pady=10)
split_btn.pack(side=LEFT, padx=20, pady=20)
preview_btn = Button(bottom_bar, text="👁️ PDF Preview", command=show_pdf_viewer, bg="#faacf4", fg="black", padx=20, pady=10)
preview_btn.pack(side=LEFT, padx=20, pady=20)

set_theme("Light")
update_image_gallery()
root.mainloop()
