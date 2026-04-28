import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageDraw, ImageFont
import threading
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
from multiprocessing import Manager

def read_image_cn(file_path):
    with open(file_path, 'rb') as f:
        img_array = np.frombuffer(f.read(), dtype=np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
    return img

def save_image_cn(img, output_path, quality=85):
    ext = os.path.splitext(output_path)[1].lower()
    if ext in ['.jpg', '.jpeg']:
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    elif ext == '.png':
        encode_param = [int(cv2.IMWRITE_PNG_COMPRESSION), 3]
    else:
        encode_param = []
    
    retval, buffer = cv2.imencode(ext, img, encode_param)
    if retval:
        with open(output_path, 'wb') as f:
            f.write(buffer)
        return True
    return False

def resize_image(img, target_width, target_height, keep_aspect):
    original_height, original_width = img.shape[:2]
    
    if keep_aspect:
        ratio = min(target_width / original_width, target_height / original_height)
        new_width = int(original_width * ratio)
        new_height = int(original_height * ratio)
    else:
        new_width = target_width
        new_height = target_height
    
    resized = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
    return resized

def add_text_watermark(img_pil, watermark_text, font_size, position, opacity):
    if not watermark_text:
        return img_pil
    
    watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(watermark_layer)
    
    try:
        font = ImageFont.truetype("arial.ttf", font_size)
    except:
        font = ImageFont.load_default()
    
    text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    text_height = text_bbox[3] - text_bbox[1]
    
    margin = 20
    if position == "top_left":
        x = margin
        y = margin
    elif position == "top_right":
        x = img_pil.width - text_width - margin
        y = margin
    elif position == "bottom_left":
        x = margin
        y = img_pil.height - text_height - margin
    elif position == "bottom_right":
        x = img_pil.width - text_width - margin
        y = img_pil.height - text_height - margin
    else:
        x = img_pil.width - text_width - margin
        y = img_pil.height - text_height - margin
    
    opacity_val = int(opacity * 2.55)
    
    draw.text((x-1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity_val))
    draw.text((x+1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity_val))
    draw.text((x-1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity_val))
    draw.text((x+1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity_val))
    draw.text((x, y), watermark_text, font=font, fill=(255, 255, 255, opacity_val))
    
    result = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
    return result.convert('RGB')

def add_logo_watermark(img_pil, logo_path, logo_size_percent, position, opacity):
    if not logo_path or not os.path.exists(logo_path):
        return img_pil
    
    try:
        logo = Image.open(logo_path).convert('RGBA')
    except Exception as e:
        print(f"无法加载Logo: {e}")
        return img_pil
    
    max_logo_width = int(img_pil.width * logo_size_percent)
    max_logo_height = int(img_pil.height * logo_size_percent)
    
    logo_ratio = logo.width / logo.height
    if max_logo_width / logo_ratio > max_logo_height:
        new_logo_height = max_logo_height
        new_logo_width = int(new_logo_height * logo_ratio)
    else:
        new_logo_width = max_logo_width
        new_logo_height = int(new_logo_width / logo_ratio)
    
    logo = logo.resize((new_logo_width, new_logo_height), Image.Resampling.LANCZOS)
    
    margin = 20
    if position == "top_left":
        x = margin
        y = margin
    elif position == "top_right":
        x = img_pil.width - new_logo_width - margin
        y = margin
    elif position == "bottom_left":
        x = margin
        y = img_pil.height - new_logo_height - margin
    elif position == "bottom_right":
        x = img_pil.width - new_logo_width - margin
        y = img_pil.height - new_logo_height - margin
    else:
        x = img_pil.width - new_logo_width - margin
        y = img_pil.height - new_logo_height - margin
    
    watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
    
    logo_data = logo.getdata()
    new_logo_data = []
    opacity_val = opacity / 100.0
    
    for item in logo_data:
        if len(item) == 4:
            r, g, b, a = item
            new_a = int(a * opacity_val)
            new_logo_data.append((r, g, b, new_a))
        else:
            r, g, b = item[:3]
            new_a = int(255 * opacity_val)
            new_logo_data.append((r, g, b, new_a))
    
    logo.putdata(new_logo_data)
    
    watermark_layer.paste(logo, (x, y), mask=logo.split()[3] if 'A' in logo.getbands() else None)
    
    result = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
    return result.convert('RGB')

def process_single_image(args):
    (file_path, output_folder, target_width, target_height, keep_aspect,
     quality, watermark_type, watermark_text, font_size, position,
     opacity, logo_path, logo_size_percent, input_folder) = args
    
    filename = os.path.basename(file_path)
    
    img = read_image_cn(file_path)
    if img is None:
        return False, f"无法读取图片: {filename}"
    
    resized_img = resize_image(img, target_width, target_height, keep_aspect)
    
    img_rgb = cv2.cvtColor(resized_img, cv2.COLOR_BGR2RGB)
    img_pil = Image.fromarray(img_rgb)
    
    if watermark_type == "text":
        img_pil = add_text_watermark(img_pil, watermark_text, font_size, position, opacity)
    elif watermark_type == "logo":
        img_pil = add_logo_watermark(img_pil, logo_path, logo_size_percent, position, opacity)
    
    if not output_folder:
        output_folder = os.path.join(input_folder, "output")
        if not os.path.exists(output_folder):
            try:
                os.makedirs(output_folder)
            except:
                pass
    
    name, ext = os.path.splitext(filename)
    output_filename = f"{name}_processed.jpg"
    output_path = os.path.join(output_folder, output_filename)
    
    try:
        if img_pil.mode == 'RGBA':
            img_pil = img_pil.convert('RGB')
        
        result_bgr = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        success = save_image_cn(result_bgr, output_path, quality)
        
        if success:
            return True, f"处理成功: {filename}"
        else:
            return False, f"保存失败: {filename}"
    except Exception as e:
        return False, f"处理失败: {filename}, 错误: {str(e)}"

class PhotoProcessor:
    def __init__(self, root):
        self.root = root
        self.root.title("批量图片处理工具")
        self.root.geometry("900x750")
        self.root.resizable(False, False)
        
        self.input_folder = tk.StringVar()
        self.output_folder = tk.StringVar()
        self.scale_width = tk.IntVar(value=1920)
        self.scale_height = tk.IntVar(value=1080)
        self.keep_aspect = tk.BooleanVar(value=True)
        self.quality = tk.IntVar(value=85)
        self.watermark_type = tk.StringVar(value="none")
        self.watermark_text = tk.StringVar(value="我的水印")
        self.watermark_position = tk.StringVar(value="bottom_right")
        self.watermark_opacity = tk.IntVar(value=50)
        self.font_size = tk.IntVar(value=36)
        self.logo_path = tk.StringVar()
        self.logo_size = tk.IntVar(value=100)
        self.image_files = []
        self.processed_count = 0
        self.total_count = 0
        self.is_processing = False
        self.executor = None
        self.futures = []
        
        self.create_widgets()
    
    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        folder_frame = ttk.LabelFrame(main_frame, text="文件夹选择", padding="10")
        folder_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(folder_frame, text="输入文件夹:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(folder_frame, textvariable=self.input_folder, width=70).grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(folder_frame, text="浏览", command=self.select_input_folder).grid(row=0, column=2, padx=5, pady=2)
        
        ttk.Label(folder_frame, text="输出文件夹:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(folder_frame, textvariable=self.output_folder, width=70).grid(row=1, column=1, padx=5, pady=2)
        ttk.Button(folder_frame, text="浏览", command=self.select_output_folder).grid(row=1, column=2, padx=5, pady=2)
        
        self.file_count_label = ttk.Label(folder_frame, text="已选择 0 个图片文件")
        self.file_count_label.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)
        
        size_frame = ttk.LabelFrame(main_frame, text="图片尺寸设置", padding="10")
        size_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(size_frame, text="目标宽度:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(size_frame, textvariable=self.scale_width, width=10).grid(row=0, column=1, padx=5, pady=2)
        ttk.Label(size_frame, text="像素").grid(row=0, column=2, sticky=tk.W, pady=2)
        
        ttk.Label(size_frame, text="目标高度:").grid(row=0, column=3, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(size_frame, textvariable=self.scale_height, width=10).grid(row=0, column=4, padx=5, pady=2)
        ttk.Label(size_frame, text="像素").grid(row=0, column=5, sticky=tk.W, pady=2)
        
        ttk.Checkbutton(size_frame, text="保持原始比例", variable=self.keep_aspect).grid(row=0, column=6, padx=20, pady=2)
        
        quality_frame = ttk.LabelFrame(main_frame, text="JPEG质量设置", padding="10")
        quality_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(quality_frame, text="质量:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.quality_scale = ttk.Scale(quality_frame, from_=10, to=100, variable=self.quality, orient=tk.HORIZONTAL, length=600)
        self.quality_scale.grid(row=0, column=1, padx=5, pady=2)
        self.quality_label = ttk.Label(quality_frame, text="85%")
        self.quality_label.grid(row=0, column=2, padx=5, pady=2)
        
        self.quality_scale.configure(command=self.update_quality_label)
        
        watermark_frame = ttk.LabelFrame(main_frame, text="水印设置", padding="10")
        watermark_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(watermark_frame, text="水印类型:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Radiobutton(watermark_frame, text="无水印", variable=self.watermark_type, value="none", command=self.toggle_watermark_options).grid(row=0, column=1, padx=10, pady=2)
        ttk.Radiobutton(watermark_frame, text="文字水印", variable=self.watermark_type, value="text", command=self.toggle_watermark_options).grid(row=0, column=2, padx=10, pady=2)
        ttk.Radiobutton(watermark_frame, text="Logo水印", variable=self.watermark_type, value="logo", command=self.toggle_watermark_options).grid(row=0, column=3, padx=10, pady=2)
        
        self.text_watermark_frame = ttk.Frame(watermark_frame)
        self.text_watermark_frame.grid(row=1, column=0, columnspan=7, sticky=tk.W, pady=5)
        self.text_watermark_frame.grid_remove()
        
        ttk.Label(self.text_watermark_frame, text="水印文字:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(self.text_watermark_frame, textvariable=self.watermark_text, width=30).grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.text_watermark_frame, text="字体大小:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(self.text_watermark_frame, textvariable=self.font_size, width=5).grid(row=0, column=3, padx=5, pady=2)
        
        self.logo_watermark_frame = ttk.Frame(watermark_frame)
        self.logo_watermark_frame.grid(row=2, column=0, columnspan=7, sticky=tk.W, pady=5)
        self.logo_watermark_frame.grid_remove()
        
        ttk.Label(self.logo_watermark_frame, text="Logo文件:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(self.logo_watermark_frame, textvariable=self.logo_path, width=50).grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(self.logo_watermark_frame, text="浏览", command=self.select_logo_file).grid(row=0, column=2, padx=5, pady=2)
        
        ttk.Label(self.logo_watermark_frame, text="Logo尺寸:").grid(row=0, column=3, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(self.logo_watermark_frame, textvariable=self.logo_size, width=5).grid(row=0, column=4, padx=5, pady=2)
        ttk.Label(self.logo_watermark_frame, text="%").grid(row=0, column=5, sticky=tk.W, pady=2)
        
        common_watermark_frame = ttk.Frame(watermark_frame)
        common_watermark_frame.grid(row=3, column=0, columnspan=7, sticky=tk.W, pady=5)
        common_watermark_frame.grid_remove()
        
        ttk.Label(common_watermark_frame, text="水印位置:").grid(row=0, column=0, sticky=tk.W, pady=2)
        position_combo = ttk.Combobox(common_watermark_frame, textvariable=self.watermark_position, values=["左上角", "右上角", "左下角", "右下角"], width=10, state="readonly")
        position_combo.grid(row=0, column=1, padx=5, pady=2)
        position_combo.current(3)
        position_combo.bind("<<ComboboxSelected>>", self.map_position_value)
        self.position_combo = position_combo
        
        ttk.Label(common_watermark_frame, text="透明度:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        self.opacity_scale = ttk.Scale(common_watermark_frame, from_=10, to=100, variable=self.watermark_opacity, orient=tk.HORIZONTAL, length=200)
        self.opacity_scale.grid(row=0, column=3, padx=5, pady=2)
        self.opacity_label = ttk.Label(common_watermark_frame, text="50%")
        self.opacity_label.grid(row=0, column=4, padx=5, pady=2)
        self.common_watermark_frame = common_watermark_frame
        
        self.opacity_scale.configure(command=self.update_opacity_label)
        
        progress_frame = ttk.LabelFrame(main_frame, text="处理进度", padding="10")
        progress_frame.pack(fill=tk.X, pady=5)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100, length=750, mode='determinate')
        self.progress_bar.pack(fill=tk.X, pady=5)
        
        self.status_label = ttk.Label(progress_frame, text="准备就绪")
        self.status_label.pack(anchor=tk.W, pady=2)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        self.start_button = ttk.Button(button_frame, text="开始处理", command=self.start_processing)
        self.start_button.pack(side=tk.RIGHT, padx=10)
        
        self.stop_button = ttk.Button(button_frame, text="停止处理", command=self.stop_processing, state=tk.DISABLED)
        self.stop_button.pack(side=tk.RIGHT, padx=10)
    
    def select_input_folder(self):
        folder = filedialog.askdirectory(title="选择输入文件夹")
        if folder:
            self.input_folder.set(folder)
            self.scan_image_files()
    
    def select_output_folder(self):
        folder = filedialog.askdirectory(title="选择输出文件夹")
        if folder:
            self.output_folder.set(folder)
    
    def select_logo_file(self):
        file_path = filedialog.askopenfilename(
            title="选择Logo文件",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.bmp *.gif"), ("所有文件", "*.*")]
        )
        if file_path:
            self.logo_path.set(file_path)
    
    def scan_image_files(self):
        folder = self.input_folder.get()
        if not folder or not os.path.exists(folder):
            self.image_files = []
            self.file_count_label.config(text="已选择 0 个图片文件")
            return
        
        supported_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.tif')
        self.image_files = []
        
        for filename in os.listdir(folder):
            if filename.lower().endswith(supported_extensions):
                self.image_files.append(os.path.join(folder, filename))
        
        self.file_count_label.config(text=f"已选择 {len(self.image_files)} 个图片文件")
    
    def toggle_watermark_options(self):
        watermark_type = self.watermark_type.get()
        
        if watermark_type == "none":
            self.text_watermark_frame.grid_remove()
            self.logo_watermark_frame.grid_remove()
            self.common_watermark_frame.grid_remove()
        elif watermark_type == "text":
            self.text_watermark_frame.grid()
            self.logo_watermark_frame.grid_remove()
            self.common_watermark_frame.grid()
        elif watermark_type == "logo":
            self.text_watermark_frame.grid_remove()
            self.logo_watermark_frame.grid()
            self.common_watermark_frame.grid()
    
    def map_position_value(self, event=None):
        position_map = {
            "左上角": "top_left",
            "右上角": "top_right",
            "左下角": "bottom_left",
            "右下角": "bottom_right"
        }
        display_value = self.position_combo.get()
        if display_value in position_map:
            self.watermark_position.set(position_map[display_value])
    
    def update_quality_label(self, value=None):
        self.quality_label.config(text=f"{int(self.quality.get())}%")
    
    def update_opacity_label(self, value=None):
        self.opacity_label.config(text=f"{int(self.watermark_opacity.get())}%")
    
    def start_processing(self):
        if not self.input_folder.get() or not os.path.exists(self.input_folder.get()):
            messagebox.showerror("错误", "请选择有效的输入文件夹")
            return
        
        if not self.image_files:
            messagebox.showwarning("警告", "输入文件夹中没有找到图片文件")
            return
        
        if self.watermark_type.get() == "logo":
            if not self.logo_path.get() or not os.path.exists(self.logo_path.get()):
                messagebox.showerror("错误", "请选择有效的Logo文件")
                return
        
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.is_processing = True
        
        self.processed_count = 0
        self.total_count = len(self.image_files)
        self.progress_var.set(0)
        self.status_label.config(text="开始处理...")
        
        processing_thread = threading.Thread(target=self.process_images_multiprocess)
        processing_thread.daemon = True
        processing_thread.start()
    
    def process_images_multiprocess(self):
        tasks = []
        for file_path in self.image_files:
            task_args = (
                file_path,
                self.output_folder.get(),
                self.scale_width.get(),
                self.scale_height.get(),
                self.keep_aspect.get(),
                self.quality.get(),
                self.watermark_type.get(),
                self.watermark_text.get(),
                self.font_size.get(),
                self.watermark_position.get(),
                self.watermark_opacity.get(),
                self.logo_path.get(),
                self.logo_size.get() / 100.0,
                self.input_folder.get()
            )
            tasks.append(task_args)
        
        num_workers = min(multiprocessing.cpu_count(), 4)
        
        try:
            with ProcessPoolExecutor(max_workers=num_workers) as executor:
                self.executor = executor
                self.futures = {executor.submit(process_single_image, task): task for task in tasks}
                
                for future in as_completed(self.futures):
                    if not self.is_processing:
                        for f in self.futures:
                            f.cancel()
                        break
                    
                    try:
                        success, message = future.result()
                        self.processed_count += 1
                        
                        progress = (self.processed_count / self.total_count) * 100
                        task = self.futures[future]
                        filename = os.path.basename(task[0])
                        
                        self.root.after(0, lambda p=progress, f=filename: self.update_progress(p, f))
                        print(message)
                    except Exception as e:
                        print(f"处理出错: {e}")
                        self.processed_count += 1
                        progress = (self.processed_count / self.total_count) * 100
                        self.root.after(0, lambda p=progress: self.update_progress(p, "出错"))
            
            self.root.after(0, self.processing_complete)
        except Exception as e:
            print(f"多进程处理出错: {e}")
            self.root.after(0, self.processing_complete)
    
    def update_progress(self, progress, filename):
        self.progress_var.set(progress)
        self.status_label.config(text=f"正在处理: {filename} ({self.processed_count}/{self.total_count})")
    
    def processing_complete(self):
        self.is_processing = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        
        if self.processed_count == self.total_count:
            self.status_label.config(text=f"处理完成！共处理 {self.processed_count} 张图片")
            messagebox.showinfo("完成", f"处理完成！\n共处理 {self.processed_count} 张图片\n（使用多进程加速）")
        else:
            self.status_label.config(text=f"处理已停止。已处理 {self.processed_count}/{self.total_count} 张图片")
            messagebox.showinfo("已停止", f"处理已停止。\n已处理 {self.processed_count}/{self.total_count} 张图片")
    
    def stop_processing(self):
        self.is_processing = False
        self.status_label.config(text="正在停止处理...")
        self.stop_button.config(state=tk.DISABLED)
        
        if self.executor:
            for future in self.futures:
                future.cancel()

def main():
    multiprocessing.freeze_support()
    root = tk.Tk()
    app = PhotoProcessor(root)
    root.mainloop()

if __name__ == "__main__":
    main()
