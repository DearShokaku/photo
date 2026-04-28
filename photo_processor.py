import os
import cv2
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont
import threading

class PhotoProcessor:
    def __init__(self, root):
        self.root = root
        self.root.title("批量图片处理工具")
        self.root.geometry("900x700")
        self.root.resizable(False, False)
        
        # 变量初始化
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
        
        self.create_widgets()
    
    def create_widgets(self):
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 1. 文件夹选择区域
        folder_frame = ttk.LabelFrame(main_frame, text="文件夹选择", padding="10")
        folder_frame.pack(fill=tk.X, pady=5)
        
        # 输入文件夹
        ttk.Label(folder_frame, text="输入文件夹:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(folder_frame, textvariable=self.input_folder, width=70).grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(folder_frame, text="浏览", command=self.select_input_folder).grid(row=0, column=2, padx=5, pady=2)
        
        # 输出文件夹
        ttk.Label(folder_frame, text="输出文件夹:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(folder_frame, textvariable=self.output_folder, width=70).grid(row=1, column=1, padx=5, pady=2)
        ttk.Button(folder_frame, text="浏览", command=self.select_output_folder).grid(row=1, column=2, padx=5, pady=2)
        
        # 文件数量标签
        self.file_count_label = ttk.Label(folder_frame, text="已选择 0 个图片文件")
        self.file_count_label.grid(row=2, column=0, columnspan=3, sticky=tk.W, pady=2)
        
        # 2. 图片尺寸设置区域
        size_frame = ttk.LabelFrame(main_frame, text="图片尺寸设置", padding="10")
        size_frame.pack(fill=tk.X, pady=5)
        
        # 宽度设置
        ttk.Label(size_frame, text="目标宽度:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(size_frame, textvariable=self.scale_width, width=10).grid(row=0, column=1, padx=5, pady=2)
        ttk.Label(size_frame, text="像素").grid(row=0, column=2, sticky=tk.W, pady=2)
        
        # 高度设置
        ttk.Label(size_frame, text="目标高度:").grid(row=0, column=3, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(size_frame, textvariable=self.scale_height, width=10).grid(row=0, column=4, padx=5, pady=2)
        ttk.Label(size_frame, text="像素").grid(row=0, column=5, sticky=tk.W, pady=2)
        
        # 保持比例复选框
        ttk.Checkbutton(size_frame, text="保持原始比例", variable=self.keep_aspect).grid(row=0, column=6, padx=20, pady=2)
        
        # 3. JPEG质量设置区域
        quality_frame = ttk.LabelFrame(main_frame, text="JPEG质量设置", padding="10")
        quality_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(quality_frame, text="质量:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.quality_scale = ttk.Scale(quality_frame, from_=10, to=100, variable=self.quality, orient=tk.HORIZONTAL, length=600)
        self.quality_scale.grid(row=0, column=1, padx=5, pady=2)
        self.quality_label = ttk.Label(quality_frame, text="85%")
        self.quality_label.grid(row=0, column=2, padx=5, pady=2)
        
        # 更新质量标签
        self.quality_scale.configure(command=self.update_quality_label)
        
        # 4. 水印设置区域
        watermark_frame = ttk.LabelFrame(main_frame, text="水印设置", padding="10")
        watermark_frame.pack(fill=tk.X, pady=5)
        
        # 水印类型选择
        ttk.Label(watermark_frame, text="水印类型:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Radiobutton(watermark_frame, text="无水印", variable=self.watermark_type, value="none", command=self.toggle_watermark_options).grid(row=0, column=1, padx=10, pady=2)
        ttk.Radiobutton(watermark_frame, text="文字水印", variable=self.watermark_type, value="text", command=self.toggle_watermark_options).grid(row=0, column=2, padx=10, pady=2)
        ttk.Radiobutton(watermark_frame, text="Logo水印", variable=self.watermark_type, value="logo", command=self.toggle_watermark_options).grid(row=0, column=3, padx=10, pady=2)
        
        # 文字水印选项
        self.text_watermark_frame = ttk.Frame(watermark_frame)
        self.text_watermark_frame.grid(row=1, column=0, columnspan=7, sticky=tk.W, pady=5)
        self.text_watermark_frame.grid_remove()
        
        ttk.Label(self.text_watermark_frame, text="水印文字:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(self.text_watermark_frame, textvariable=self.watermark_text, width=30).grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Label(self.text_watermark_frame, text="字体大小:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(self.text_watermark_frame, textvariable=self.font_size, width=5).grid(row=0, column=3, padx=5, pady=2)
        
        # Logo水印选项
        self.logo_watermark_frame = ttk.Frame(watermark_frame)
        self.logo_watermark_frame.grid(row=2, column=0, columnspan=7, sticky=tk.W, pady=5)
        self.logo_watermark_frame.grid_remove()
        
        ttk.Label(self.logo_watermark_frame, text="Logo文件:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Entry(self.logo_watermark_frame, textvariable=self.logo_path, width=50).grid(row=0, column=1, padx=5, pady=2)
        ttk.Button(self.logo_watermark_frame, text="浏览", command=self.select_logo_file).grid(row=0, column=2, padx=5, pady=2)
        
        ttk.Label(self.logo_watermark_frame, text="Logo尺寸:").grid(row=0, column=3, sticky=tk.W, padx=(20, 0), pady=2)
        ttk.Entry(self.logo_watermark_frame, textvariable=self.logo_size, width=5).grid(row=0, column=4, padx=5, pady=2)
        ttk.Label(self.logo_watermark_frame, text="%").grid(row=0, column=5, sticky=tk.W, pady=2)
        
        # 通用水印选项
        common_watermark_frame = ttk.Frame(watermark_frame)
        common_watermark_frame.grid(row=3, column=0, columnspan=7, sticky=tk.W, pady=5)
        common_watermark_frame.grid_remove()
        
        ttk.Label(common_watermark_frame, text="水印位置:").grid(row=0, column=0, sticky=tk.W, pady=2)
        position_combo = ttk.Combobox(common_watermark_frame, textvariable=self.watermark_position, values=["左上角", "右上角", "左下角", "右下角"], width=10, state="readonly")
        position_combo.grid(row=0, column=1, padx=5, pady=2)
        position_combo.current(3)
        # 映射显示值到内部值
        position_combo.bind("<<ComboboxSelected>>", self.map_position_value)
        self.position_combo = position_combo
        
        ttk.Label(common_watermark_frame, text="透明度:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        self.opacity_scale = ttk.Scale(common_watermark_frame, from_=10, to=100, variable=self.watermark_opacity, orient=tk.HORIZONTAL, length=200)
        self.opacity_scale.grid(row=0, column=3, padx=5, pady=2)
        self.opacity_label = ttk.Label(common_watermark_frame, text="50%")
        self.opacity_label.grid(row=0, column=4, padx=5, pady=2)
        self.common_watermark_frame = common_watermark_frame
        
        # 更新透明度标签
        self.opacity_scale.configure(command=self.update_opacity_label)
        
        # 5. 处理进度区域
        progress_frame = ttk.LabelFrame(main_frame, text="处理进度", padding="10")
        progress_frame.pack(fill=tk.X, pady=5)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=100, length=750, mode='determinate')
        self.progress_bar.pack(fill=tk.X, pady=5)
        
        self.status_label = ttk.Label(progress_frame, text="准备就绪")
        self.status_label.pack(anchor=tk.W, pady=2)
        
        # 6. 按钮区域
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
        
        # 支持的图片格式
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
    
    def resize_image(self, img):
        original_height, original_width = img.shape[:2]
        target_width = self.scale_width.get()
        target_height = self.scale_height.get()
        
        if self.keep_aspect.get():
            # 计算缩放比例，保持原始比例
            ratio = min(target_width / original_width, target_height / original_height)
            new_width = int(original_width * ratio)
            new_height = int(original_height * ratio)
        else:
            new_width = target_width
            new_height = target_height
        
        # 使用LANCZOS插值进行高质量缩放
        resized = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_LANCZOS4)
        return resized
    
    def add_text_watermark(self, img_pil):
        watermark_text = self.watermark_text.get()
        if not watermark_text:
            return img_pil
        
        # 创建透明图层
        watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(watermark_layer)
        
        # 尝试加载字体
        font_size = self.font_size.get()
        try:
            # 尝试使用系统字体
            font = ImageFont.truetype("arial.ttf", font_size)
        except:
            # 如果失败，使用默认字体
            font = ImageFont.load_default()
        
        # 计算文本大小
        text_bbox = draw.textbbox((0, 0), watermark_text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        
        # 计算水印位置
        position = self.watermark_position.get()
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
        
        # 计算透明度
        opacity = int(self.watermark_opacity.get() * 2.55)  # 转换为0-255范围
        
        # 绘制水印文本（白色带黑色描边，提高可读性）
        # 描边
        draw.text((x-1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity))
        draw.text((x+1, y-1), watermark_text, font=font, fill=(0, 0, 0, opacity))
        draw.text((x-1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity))
        draw.text((x+1, y+1), watermark_text, font=font, fill=(0, 0, 0, opacity))
        # 主文本
        draw.text((x, y), watermark_text, font=font, fill=(255, 255, 255, opacity))
        
        # 合并图层
        result = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
        return result.convert('RGB')
    
    def add_logo_watermark(self, img_pil):
        logo_path = self.logo_path.get()
        if not logo_path or not os.path.exists(logo_path):
            return img_pil
        
        # 加载Logo
        try:
            logo = Image.open(logo_path).convert('RGBA')
        except Exception as e:
            print(f"无法加载Logo: {e}")
            return img_pil
        
        # 计算Logo尺寸（相对于原图的百分比）
        logo_size_percent = self.logo_size.get() / 100.0
        max_logo_width = int(img_pil.width * logo_size_percent)
        max_logo_height = int(img_pil.height * logo_size_percent)
        
        # 保持Logo的原始比例
        logo_ratio = logo.width / logo.height
        if max_logo_width / logo_ratio > max_logo_height:
            new_logo_height = max_logo_height
            new_logo_width = int(new_logo_height * logo_ratio)
        else:
            new_logo_width = max_logo_width
            new_logo_height = int(new_logo_width / logo_ratio)
        
        # 调整Logo大小
        logo = logo.resize((new_logo_width, new_logo_height), Image.Resampling.LANCZOS)
        
        # 计算水印位置
        position = self.watermark_position.get()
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
        
        # 创建透明图层
        watermark_layer = Image.new('RGBA', img_pil.size, (0, 0, 0, 0))
        
        # 调整Logo透明度
        logo_data = logo.getdata()
        new_logo_data = []
        opacity = self.watermark_opacity.get() / 100.0
        
        for item in logo_data:
            # item是(R, G, B, A)格式
            if len(item) == 4:
                r, g, b, a = item
                # 调整透明度
                new_a = int(a * opacity)
                new_logo_data.append((r, g, b, new_a))
            else:
                # 如果没有alpha通道，添加一个
                r, g, b = item[:3]
                new_a = int(255 * opacity)
                new_logo_data.append((r, g, b, new_a))
        
        logo.putdata(new_logo_data)
        
        # 将Logo粘贴到水印图层
        watermark_layer.paste(logo, (x, y), mask=logo.split()[3] if 'A' in logo.getbands() else None)
        
        # 合并图层
        result = Image.alpha_composite(img_pil.convert('RGBA'), watermark_layer)
        return result.convert('RGB')
    
    def process_image(self, file_path):
        # 读取图片
        img = cv2.imread(file_path)
        if img is None:
            return False, f"无法读取图片: {file_path}"
        
        # 1. 尺寸缩放
        resized_img = self.resize_image(img)
        
        # 2. 转换为PIL格式进行水印处理
        # OpenCV使用BGR格式，PIL使用RGB格式
        img_rgb = cv2.cvtColor(resized_img, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(img_rgb)
        
        # 3. 添加水印
        watermark_type = self.watermark_type.get()
        if watermark_type == "text":
            img_pil = self.add_text_watermark(img_pil)
        elif watermark_type == "logo":
            img_pil = self.add_logo_watermark(img_pil)
        
        # 4. 保存图片
        output_folder = self.output_folder.get()
        if not output_folder:
            # 如果没有指定输出文件夹，在输入文件夹创建output子目录
            input_folder = self.input_folder.get()
            output_folder = os.path.join(input_folder, "output")
            if not os.path.exists(output_folder):
                os.makedirs(output_folder)
        
        filename = os.path.basename(file_path)
        name, ext = os.path.splitext(filename)
        # 统一保存为JPEG格式
        output_filename = f"{name}_processed.jpg"
        output_path = os.path.join(output_folder, output_filename)
        
        try:
            # 转换回OpenCV格式保存
            if img_pil.mode == 'RGBA':
                img_pil = img_pil.convert('RGB')
            
            # 使用PIL保存以控制JPEG质量
            quality = self.quality.get()
            img_pil.save(output_path, 'JPEG', quality=quality, optimize=True)
            
            return True, f"处理成功: {filename}"
        except Exception as e:
            return False, f"保存失败: {filename}, 错误: {str(e)}"
    
    def start_processing(self):
        # 验证输入
        if not self.input_folder.get() or not os.path.exists(self.input_folder.get()):
            messagebox.showerror("错误", "请选择有效的输入文件夹")
            return
        
        if not self.image_files:
            messagebox.showwarning("警告", "输入文件夹中没有找到图片文件")
            return
        
        # 检查Logo文件（如果需要）
        if self.watermark_type.get() == "logo":
            if not self.logo_path.get() or not os.path.exists(self.logo_path.get()):
                messagebox.showerror("错误", "请选择有效的Logo文件")
                return
        
        # 禁用开始按钮，启用停止按钮
        self.start_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.NORMAL)
        self.is_processing = True
        
        # 重置进度
        self.processed_count = 0
        self.total_count = len(self.image_files)
        self.progress_var.set(0)
        self.status_label.config(text="开始处理...")
        
        # 在单独的线程中运行处理
        processing_thread = threading.Thread(target=self.process_images_thread)
        processing_thread.daemon = True
        processing_thread.start()
    
    def process_images_thread(self):
        for i, file_path in enumerate(self.image_files):
            if not self.is_processing:
                break
            
            # 更新状态
            filename = os.path.basename(file_path)
            self.root.after(0, lambda f=filename: self.status_label.config(text=f"正在处理: {f}"))
            
            # 处理图片
            success, message = self.process_image(file_path)
            
            # 更新进度
            self.processed_count += 1
            progress = (self.processed_count / self.total_count) * 100
            self.root.after(0, lambda p=progress: self.progress_var.set(p))
            
            # 显示处理结果
            print(message)
        
        # 处理完成
        self.root.after(0, self.processing_complete)
    
    def processing_complete(self):
        self.is_processing = False
        self.start_button.config(state=tk.NORMAL)
        self.stop_button.config(state=tk.DISABLED)
        
        if self.processed_count == self.total_count:
            self.status_label.config(text=f"处理完成！共处理 {self.processed_count} 张图片")
            messagebox.showinfo("完成", f"处理完成！\n共处理 {self.processed_count} 张图片")
        else:
            self.status_label.config(text=f"处理已停止。已处理 {self.processed_count}/{self.total_count} 张图片")
            messagebox.showinfo("已停止", f"处理已停止。\n已处理 {self.processed_count}/{self.total_count} 张图片")
    
    def stop_processing(self):
        self.is_processing = False
        self.status_label.config(text="正在停止处理...")
        self.stop_button.config(state=tk.DISABLED)

def main():
    root = tk.Tk()
    app = PhotoProcessor(root)
    root.mainloop()

if __name__ == "__main__":
    main()