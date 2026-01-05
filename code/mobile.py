# main.py - Kivy-based PDF Maker App for Android with Camera Support

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.textinput import TextInput
from kivy.graphics.texture import Texture
from kivy.clock import Clock
from plyer import filechooser, camera
from PIL import Image as PILImage
from fpdf import FPDF
import os
import cv2
import tempfile

selected_images = []

class PDFMakerApp(App):
    def build(self):
        self.layout = BoxLayout(orientation='vertical')

        top_buttons = BoxLayout(size_hint_y=None, height='50dp')
        add_btn = Button(text='Add Image', on_press=self.add_image)
        photo_btn = Button(text='Click Photo', on_press=self.click_photo)
        save_btn = Button(text='Save PDF', on_press=self.save_pdf)
        merge_btn = Button(text='Merge PDFs', on_press=self.merge_pdfs)
        split_btn = Button(text='Split PDF', on_press=self.split_pdf)
        top_buttons.add_widget(add_btn)
        top_buttons.add_widget(photo_btn)
        top_buttons.add_widget(save_btn)
        top_buttons.add_widget(merge_btn)
        top_buttons.add_widget(split_btn)

        self.image_grid = GridLayout(cols=2, spacing=10, size_hint_y=None)
        self.image_grid.bind(minimum_height=self.image_grid.setter('height'))
        scroll = ScrollView()
        scroll.add_widget(self.image_grid)

        self.layout.add_widget(top_buttons)
        self.layout.add_widget(scroll)

        return self.layout

    def resize_image(self, path):
        img = PILImage.open(path)
        img = img.resize((600, 800))
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
        img.save(temp_file.name)
        return temp_file.name

    def add_image(self, instance):
        paths = filechooser.open_file(multiple=True)
        if paths:
            for p in paths:
                resized = self.resize_image(p)
                selected_images.append(resized)
                self.add_thumbnail(resized)

    def add_thumbnail(self, path):
        image_widget = Image(source=path, size_hint_y=None, height=300)
        self.image_grid.add_widget(image_widget)

    def click_photo(self, instance):
        try:
            photo_path = os.path.join(tempfile.gettempdir(), "camera_image.jpg")
            camera.take_picture(filename=photo_path, on_complete=self.on_camera_complete)
        except Exception as e:
            self.show_popup("Camera Error", str(e))

    def on_camera_complete(self, path):
        if path and os.path.exists(path):
            resized = self.resize_image(path)
            selected_images.append(resized)
            self.add_thumbnail(resized)

    def save_pdf(self, instance):
        if not selected_images:
            self.show_popup("No Images", "Add at least one image before saving PDF.")
            return
        output_path = os.path.join(tempfile.gettempdir(), "output.pdf")
        pdf = FPDF()
        for img in selected_images:
            image = PILImage.open(img)
            width, height = image.size
            width, height = width * 0.264583, height * 0.264583
            pdf.add_page(format=(width, height))
            pdf.image(img, 0, 0, width, height)
        pdf.output(output_path)
        self.show_popup("Success", f"PDF saved to {output_path}")

    def merge_pdfs(self, instance):
        from PyPDF2 import PdfMerger
        paths = filechooser.open_file(multiple=True)
        if not paths:
            return
        output_path = os.path.join(tempfile.gettempdir(), "merged.pdf")
        merger = PdfMerger()
        for p in paths:
            merger.append(p)
        merger.write(output_path)
        merger.close()
        self.show_popup("Success", f"Merged PDF saved to {output_path}")

    def split_pdf(self, instance):
        from PyPDF2 import PdfReader, PdfWriter
        paths = filechooser.open_file(multiple=False)
        if not paths:
            return
        file = paths[0]
        output_dir = tempfile.gettempdir()
        reader = PdfReader(file)
        for i, page in enumerate(reader.pages):
            writer = PdfWriter()
            writer.add_page(page)
            out_path = os.path.join(output_dir, f"page_{i+1}.pdf")
            with open(out_path, 'wb') as f:
                writer.write(f)
        self.show_popup("Success", f"PDF split and saved in {output_dir}")

    def show_popup(self, title, message):
        popup = Popup(title=title, content=Label(text=message), size_hint=(0.8, 0.4))
        popup.open()

if __name__ == '__main__':
    PDFMakerApp().run()
