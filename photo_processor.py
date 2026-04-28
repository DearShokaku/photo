import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont
import threading
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing
import platform

def find_chinese_font():
    system = platform.system()
    font_paths = []
    
    if system == "Windows":
        font_paths = [
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/simsun.ttc",
            "C:/Windows/Fonts/msyhbd.ttc",
            "C:/Windows/Fonts/yugothm.ttc",
        ]
    elif system == "Darwin":
        font_paths = [
            "/System/Library/Fonts/PingFang.ttc",
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/System/Library/Fonts/华文细黑.ttc",
        ]
    elif system == "Linux":
        font_paths = [
            "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        ]
    
    for font_path in font_paths:
        if os.path.exists(font_path):
            return font_path
    
    return None

def read_image_with_chinese_path(file_path):
    try:
        with open(file_path, 'rb') as f:
            img_array = np.frombuffer(f.read(), dtype=np.uint8)
            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
            return img
    except Exception as e:
        print(f"读取图片失败: {e}")
        return None

def save_image_with_chinese_path(img, output_path, quality=85):
    try:
        ext = os.path.splitext(output_path)[1].lower()
        if ext in ['.jpg', '.jpeg']:
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
        elif ext == '.png':
            encode_param = [int(cv2.IMWRITE_PNG_COMPRESSION), 3]
        else:
            encode_param = []
        
        _, img_encoded = cv2.imencode(ext, img, encode_param)
        with open(output_path, 'wb') as f:
            f.write(img_encoded.tobytes())
        return True
    except Exception as e:
        print(f"保存图片失败: {e}")
        return False

def get_position_coords(position, img_width, img_height, item_width, item_height, margin=20):
    position_map = {
        "top_left": (margin, margin),
        "top_right": (img_width - item_width - margin, margin),
        "bottom_left": (margin, img_height - item_height - margin),
        "bottom_right": (img_width - item_width - margin, img_height - item_height - margin),
        "左上角": (margin, margin),
        "右上角": (img_width - item_width - margin, margin),
        "左下角": (margin, img_height - item_height - margin),
        "右下角": (img_width - item_width - margin, img_height - item_height - margin),
    }
    return position_map.get(position, (img_width - item_width - margin, img_height - item_height - margin))

def process_single_image(params):
    try:
        file_path, output_folder, scale_width, scale_height, keep_aspect, quality, watermark_type, watermark_text, watermark_position, watermark_opacity, font_size, logo_path, logo_size = params
        
        img = read_image_with_chinese_path(file_path)
        if img is None:
            return False, f"无法读取图片: {file_path}"
        
        original_height, original_width = img.shape[:2]
        
        if keep_aspect:
            ratio = min(scale_width / original_width, scale_height / original_height)
            new_width = int(original_width * ratio)
            new_height = int(original_height * ratio)
        else:
            new_width = scale_width
            new_height = scale_height
        
        resized_img = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
        
        if watermark_type != "none":
            img_rgb = cv2.cvtColor(resized_img, cv2.COLOR_BGR2RGB)
            img_pil = Image.fromarray(img_rgb)
            
            if watermark_type == "text" and watermark_text:
                watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(watermark_layer)
                
                chinese_font = find_chinese_font()
                try:
                    if chinese_font:
                        font = ImageFont.truetype(chinese_font, font_size)
                    else:
                        font = ImageFont.truetype("arial.ttf", font_size)
                except:
                    font = ImageFont.load_default()
                
                text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]
                
                x, y = get_position_coords(watermark_position, img_pil.width, img_pil.height, text_width, text_height)
                
                opacity = int(watermark_opacity * 2.55)
                
                draw.text((x-1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity))
                draw.text((x+1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity))
                draw.text((x-1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity))
                draw.text((x+1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity))
                draw.text((x, y), watermark_text, font=font, fill=(255, 255, 255, opacity))
                
                img_pil = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
                img_pil = img_pil.convert('RGB')
            
            elif watermark_type == "logo" and logo_path and os.path.exists(logo_path):
                try:
                    logo = Image.open(logo_path).convert('RGBA')
                    
                    logo_size_percent = logo_size / 100.0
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
                    
                    x, y = get_position_coords(watermark_position, img_pil.width, img_pil.height, new_logo_width, new_logo_height)
                    
                    watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
                    
                    logo_data = logo.getdata()
                    new_logo_data = []
                    opacity = watermark_opacity / 100.0
                    
                    for item in logo_data:
                        if len(item) == 4:
                            r, g, b, a = item
                            new_a = int(a * opacity)
                            new_logo_data.append((r, g, b, new_a))
                        else:
                            r, g, b = item[:3]
                            new_a = int(255 * opacity)
                            new_logo_data.append((r, g, b, new_a))
                    
                    logo.putdata(new_logo_data)
                    
                    if 'A' in logo.getbands():
                        mask = logo.split()[3]
                    else:
                        mask = None
                    
                    watermark_layer.paste(logo, (x, y), mask=mask)
                    
                    img_pil = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
                    img_pil = img_pil.convert('RGB')
                except Exception as e:
                    print(f"处理Logo水印失败: {e}")
            
            resized_img = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        
        if not os.path.exists(output_folder):
            os.makedirs(output_folder)
        
        filename = os.path.basename(file_path)
        name, ext = os.path.splitext(filename)
        output_filename = f"{name}_processed.jpg"
        output_path = os.path.join(output_folder, output_filename)
        
        success = save_image_with_chinese_path(resized_img, output_path, quality)
        
        if success:
            return True, f"处理成功: {filename}"
        else:
            return False, f"保存失败: {filename}"
    
    except Exception as e:
        import traceback
        error_msg = f"处理图片时发生异常: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        return False, error_msg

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
        self.watermark_position = tk.StringVar(value="右下角")
        self.watermark_opacity = tk.IntVar(value=50)
        self.font_size = tk.IntVar(value=36)
        self.logo_path = tk.StringVar()
        self.logo_size = tk.IntVar(value=100)
        self.image_files = []
        self.processed_count = 0
        self.success_count = 0
        self.failed_count = 0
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
        self.position_combo = position_combo
        
        ttk.Label(common_watermark_frame, text="透明度:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        self.opacity_scale = ttk.Scale(common_watermark_frame, from_=10, to=100, variable=self.watermark_opacity, orient=tk.HORIZONTAL, length=200)
        self.opacity_scale.grid(row=0, column=3, padx=5, pady=2)
        self.opacity_label = ttk.Label(common_watermark_frame, text="50%")
        self.opacity_label.grid(row=0, column=4, padx=5, pady=2)
        self.common_watermark_frame = common_watermark_frame
        
        self.opacity_scale.configure(command=self.update_opacity_label)
        
        performance_frame = ttk.LabelFrame(main_frame, text="性能设置", padding="10")
        performance_frame.pack(fill=tk.X, pady=5)
        
        self.num_workers = tk.IntVar(value=multiprocessing.cpu_count())
        ttk.Label(performance_frame, text="并行进程数:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Spinbox(performance_frame, from_=1, to=multiprocessing.cpu_count(), textvariable=self.num_workers, width=5).grid(row=0, column=1, padx=5, pady=2)
        ttk.Label(performance_frame, text=f"(系统CPU核心数: {multiprocessing.cpu_count()})").grid(row=0, column=2, sticky=tk.W, padx=5, pady=2)
        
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
        self.success_count = 0
        self.failed_count = 0
        self.total_count = len(self.image_files)
        self.progress_var.set(0)
        self.status_label.config(text="开始处理...")
        
        output_folder = self.output_folder.get()
        if not output_folder:
            input_folder = self.input_folder.get()
            output_folder = os.path.join(input_folder, "output")
        
        processing_params = []
        for file_path in self.image_files:
            params = (
                file_path,
                output_folder,
                self.scale_width.get(),
                self.scale_height.get(),
                self.keep_aspect.get(),
                self.quality.get(),
                self.watermark_type.get(),
                self.watermark_text.get(),
                self.watermark_position.get(),
                self.watermark_opacity.get(),
                self.font_size.get(),
                self.logo_path.get(),
                self.logo_size.get()
            )
            processing_params.append(params)
        
        processing_thread = threading.Thread(
            target=self.process_images_parallel,
            args=(processing_params,)
        )
        processing_thread.daemon = True
        processing_thread.start()
    
    def process_images_parallel(self, processing_params):
        num_workers = min(self.num_workers.get(), len(processing_params))
        
        try:
            with ProcessPoolExecutor(max_workers=num_workers) as executor:
                self.executor = executor
                self.futures = {executor.submit(process_single_image, params): params for params in processing_params}
                
                for future in as_completed(self.futures):
                    if not self.is_processing:
                        break
                    
                    try:
                        success, message = future.result()
                        self.processed_count += 1
                        
                        if success:
                            self.success_count += 1
                        else:
                            self.failed_count += 1
                        
                        progress = (self.processed_count / self.total_count) * 100
                        self.root.after(0, lambda p=progress: self.progress_var.set(p))
                        
                        filename = os.path.basename(self.futures[future][0])
                        status_text = f"已处理: {filename} ({'成功' if success else '失败'})"
                        self.root.after(0, lambda t=status_text: self.status_label.config(text=t))
                        
                        print(message)
                    except Exception as e:
                        self.processed_count += 1
                        self.failed_count += 1
                        print(f"处理任务失败: {e}")
        except Exception as e:
            print(f"并行处理出错: {e}")
        
        self.root.after(0, self.processing_complete)
    
    def processing_complete(self):
        self.is_processing = False
        self.executor = None
        self.futures = []
        
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        
        if self.failed_count == 0:
            if self.processed_count == self.total_count:
                self.status_label.config(text=f"处理完成！全部成功，共 {self.success_count} 张图片")
                messagebox.showinfo("完成", f"处理完成！\n全部成功，共 {self.success_count} 张图片")
            else:
                self.status_label.config(text=f"处理已停止。已处理 {self.processed_count}/{self.total_count} 张图片")
                messagebox.showinfo("已停止", f"处理已停止。\n已处理 {self.processed_count}/{self.total_count} 张图片")
        else:
            if self.processed_count == self.total_count:
                self.status_label.config(text=f"处理完成！成功 {self.success_count} 张，失败 {self.failed_count} 张")
                messagebox.showwarning("完成（有失败）", 
                    f"处理完成！\n\n成功: {self.success_count} 张\n失败: {self.failed_count} 张\n\n请查看控制台输出了解详细错误信息。")
            else:
                self.status_label.config(text=f"处理已停止。成功 {self.success_count} 张，失败 {self.failed_count} 张")
                messagebox.showinfo("已停止", 
                    f"处理已停止。\n\n成功: {self.success_count} 张\n失败: {self.failed_count} 张")
    
    def stop_processing(self):
        self.is_processing = False
        self.status_label.config(text="正在停止处理...")
        self.stop_button.config(state=tk.DISABLED)
        
        if self.executor:
            self.executor.shutdown(wait=False, cancel_futures=True)

def main():
    multiprocessing.freeze_support()
    root = tk.Tk()
    app = PhotoProcessor(root)
    root.mainloop()

if __name__ == "__main__":
    main()
