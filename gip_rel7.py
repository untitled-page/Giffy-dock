import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser
from PIL import Image, ImageTk, ImageDraw
from PIL import ImageEnhance
import os

# === Размеры поля ===
FIELD_WIDTH = 834
FIELD_HEIGHT = 766

DIODE_SIZE = 36
H_SPACING = 10
V_SPACING = 4

row_counts = [14, 15, 16] + list(range(15, 2, -1))
DIODE_POSITIONS = []
grid_height = len(row_counts) * DIODE_SIZE + (len(row_counts) - 1) * V_SPACING
start_y = (FIELD_HEIGHT - grid_height) // 2

for row_idx, count in enumerate(row_counts):
    row_width = count * DIODE_SIZE + (count - 1) * H_SPACING
    start_x_row = (FIELD_WIDTH - row_width) // 2
    cy = start_y + row_idx * (DIODE_SIZE + V_SPACING) + DIODE_SIZE // 2
    for col in range(count):
        cx = start_x_row + col * (DIODE_SIZE + H_SPACING) + DIODE_SIZE // 2
        DIODE_POSITIONS.append((cx, cy))

class App:
    def __init__(self, root):
        self.root = root
        self.original_frames = []
        self.frame_durations = []
        self.result_frames = []
        self.display_photo = None
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.dragging = False
        self.last_x = 0
        self.last_y = 0
        self.view_mode = "grid"
        self.is_animating = False
        self.anim_after_id = None

        # Настройки
        self.custom_delay = 100
        self.sample_size = 6
        self.ignore_original_delay = False
        self.loop_preview = False
        self.fill_empty = False
        self.fill_color = (255, 0, 0)
        self.saturation = 1.0  # Новая настройка насыщенности

        # Рисование
        self.drawing_layers = [Image.new('RGB', (FIELD_WIDTH, FIELD_HEIGHT), (0, 0, 0))]
        self.current_layer = 0
        self.drawing = False
        self.brush_size = 5
        self.brush_color = (255, 255, 255)
        self.eraser_mode = False
        self.show_underlay = False  # Новая опция

        # История изменений для отмены
        self.layer_history = [[] for _ in range(20)]  # История для 20 слоев
        self.max_history = 10  # Максимум 10 шагов отмены
        self.current_history_index = -1

        # Режим интерфейса
        self.interface_mode = "image"  # "image" или "drawing"

        self.setup_ui()
        self.draw_overlay()
        self.create_status_bar()

    def create_status_bar(self):
        """Создает статусную строку"""
        self.status_var = tk.StringVar()
        self.status_var.set("Готово")
        self.status_bar = tk.Label(self.root, textvariable=self.status_var, bd=1, relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    def update_status(self, message):
        """Обновляет статусную строку"""
        self.status_var.set(message)
        self.root.update_idletasks()  # Обновляем интерфейс немедленно

    def setup_ui(self):
        # Режимы интерфейса
        mode_frame = tk.Frame(self.root)
        mode_frame.pack(pady=2)

        tk.Button(mode_frame, text="Изображение/GIF", command=self.switch_to_image_mode, width=15).pack(side=tk.LEFT, padx=2)
        tk.Button(mode_frame, text="Рисование", command=self.switch_to_drawing_mode, width=15).pack(side=tk.LEFT, padx=2)

        # Основная панель кнопок (изменяется в зависимости от режима)
        self.main_buttons_frame = tk.Frame(self.root)
        self.main_buttons_frame.pack(pady=2)

        # Обновляем интерфейс в зависимости от режима
        self.update_interface_mode()

    def update_interface_mode(self):
        # Очищаем текущую панель
        for widget in self.main_buttons_frame.winfo_children():
            widget.destroy()

        if self.interface_mode == "image":
            self.setup_image_mode_ui()
        else:  # drawing
            self.setup_drawing_mode_ui()

    def switch_to_image_mode(self):
        self.interface_mode = "image"
        self.update_interface_mode()

    def switch_to_drawing_mode(self):
        self.interface_mode = "drawing"
        self.update_interface_mode()

    def setup_image_mode_ui(self):
        # Кнопки для режима изображения
        btn_frame1 = tk.Frame(self.main_buttons_frame)
        btn_frame1.pack(pady=2)
        tk.Button(btn_frame1, text="1. Загрузить", command=self.load_image, width=15).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="2. Обработать", command=self.process_all_frames, width=15).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="3. Сохранить", command=self.save_result, width=15).pack(side=tk.LEFT, padx=2)

        btn_frame2 = tk.Frame(self.main_buttons_frame)
        btn_frame2.pack(pady=2)
        tk.Button(btn_frame2, text="4. Сетка / Диоды", command=self.toggle_view_mode, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame2, text="5. Показать GIF", command=self.preview_animation, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame2, text="6. Очистить слой", command=self.clear_current_layer, width=10).pack(side=tk.LEFT, padx=2)

        # Основные настройки
        settings_frame = tk.Frame(self.root)
        settings_frame.pack(pady=3)

        # Удаляем старые элементы, если они есть
        for widget in self.root.winfo_children():
            if hasattr(widget, 'winfo_class') and widget.winfo_class() == 'Frame':
                if widget != self.main_buttons_frame and widget != settings_frame and not hasattr(widget, 'canvas'):
                    widget.destroy()

        delay_frame = tk.Frame(settings_frame)
        delay_frame.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(delay_frame, text="Задержка (мс):").pack(side=tk.LEFT)
        self.delay_var = tk.StringVar(value="100")
        delay_entry = tk.Entry(delay_frame, textvariable=self.delay_var, width=5)
        delay_entry.pack(side=tk.LEFT, padx=(5, 5))
        delay_entry.bind("<FocusOut>", self.update_settings)
        delay_entry.bind("<Return>", lambda e: self.update_settings())

        self.ignore_delay_var = tk.BooleanVar(value=False)
        ignore_cb = tk.Checkbutton(settings_frame, text="Игнорировать исходную задержку GIF", variable=self.ignore_delay_var, command=self.update_settings)
        ignore_cb.pack(side=tk.LEFT, padx=(0, 8))

        sample_frame = tk.Frame(settings_frame)
        sample_frame.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(sample_frame, text="Центр пикс:").pack(side=tk.LEFT)
        self.sample_var = tk.StringVar(value="6")
        sample_entry = tk.Entry(sample_frame, textvariable=self.sample_var, width=3)
        sample_entry.pack(side=tk.LEFT, padx=(5, 0))
        sample_entry.bind("<FocusOut>", self.update_settings)
        sample_entry.bind("<Return>", lambda e: self.update_settings())

        self.loop_var = tk.BooleanVar(value=False)
        loop_cb = tk.Checkbutton(settings_frame, text="Циклично", variable=self.loop_var, command=self.update_settings)
        loop_cb.pack(side=tk.LEFT, padx=(0, 8))

        self.fill_var = tk.BooleanVar(value=False)
        fill_cb = tk.Checkbutton(settings_frame, text="Заливка пустых", variable=self.fill_var, command=self.toggle_fill_color)
        fill_cb.pack(side=tk.LEFT, padx=(0, 5))
        self.fill_color_btn = tk.Button(settings_frame, text="Цвет", command=self.choose_fill_color, width=6)
        self.fill_color_btn.pack(side=tk.LEFT)

        # Настройки насыщенности
        saturation_frame = tk.Frame(settings_frame)
        saturation_frame.pack(side=tk.LEFT, padx=(8, 0))
        tk.Label(saturation_frame, text="Насыщенность:").pack(side=tk.LEFT)
        self.saturation_var = tk.DoubleVar(value=1.0)
        saturation_scale = tk.Scale(saturation_frame, from_=0.0, to=2.0, orient=tk.HORIZONTAL, variable=self.saturation_var, length=100, showvalue=True, resolution=0.1, command=self.update_settings)
        saturation_scale.pack(side=tk.LEFT, padx=(5, 0))

        # Canvas
        if not hasattr(self, 'canvas'):
            self.canvas = tk.Canvas(self.root, width=FIELD_WIDTH, height=FIELD_HEIGHT, bg='black')
            self.canvas.pack()

        self.canvas.bind("<MouseWheel>", self.on_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self.on_mousewheel(type('event', (), {'delta': 120})()))
        self.canvas.bind("<Button-5>", lambda e: self.on_mousewheel(type('event', (), {'delta': -120})()))
        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)

    def setup_drawing_mode_ui(self):
        # Кнопки для режима рисования
        btn_frame1 = tk.Frame(self.main_buttons_frame)
        btn_frame1.pack(pady=2)
        tk.Button(btn_frame1, text="+ Чистый слой", command=self.add_empty_layer, width=12).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="Отменить", command=self.undo_layer, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="Отразить", command=self.mirror_layer, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="Поворот", command=self.rotate_layer, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame1, text="Подложка", command=self.toggle_underlay, width=10).pack(side=tk.LEFT, padx=2)

        # Настройки кисти
        brush_frame = tk.Frame(self.root)
        brush_frame.pack(pady=3)

        tk.Label(brush_frame, text="Кисть:").pack(side=tk.LEFT)
        self.brush_size_var = tk.IntVar(value=5)
        brush_scale = tk.Scale(brush_frame, from_=1, to=50, orient=tk.HORIZONTAL, variable=self.brush_size_var, length=100, showvalue=True, command=self.update_brush_from_scale)
        brush_scale.pack(side=tk.LEFT, padx=(5, 15))

        self.brush_color_btn = tk.Button(brush_frame, text="Цвет кисти", command=self.choose_brush_color, width=12)
        self.brush_color_btn.pack(side=tk.LEFT, padx=(0, 15))

        self.eraser_var = tk.BooleanVar(value=False)
        eraser_cb = tk.Checkbutton(brush_frame, text="Ластик", variable=self.eraser_var, command=self.toggle_eraser)
        eraser_cb.pack(side=tk.LEFT)

        # Основные настройки
        settings_frame = tk.Frame(self.root)
        settings_frame.pack(pady=3)

        sample_frame = tk.Frame(settings_frame)
        sample_frame.pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(sample_frame, text="Центр пикс:").pack(side=tk.LEFT)
        self.sample_var = tk.StringVar(value="6")
        sample_entry = tk.Entry(sample_frame, textvariable=self.sample_var, width=3)
        sample_entry.pack(side=tk.LEFT, padx=(5, 0))
        sample_entry.bind("<FocusOut>", self.update_settings)
        sample_entry.bind("<Return>", lambda e: self.update_settings())

        self.fill_var = tk.BooleanVar(value=False)
        fill_cb = tk.Checkbutton(settings_frame, text="Заливка пустых", variable=self.fill_var, command=self.toggle_fill_color)
        fill_cb.pack(side=tk.LEFT, padx=(0, 5))
        self.fill_color_btn = tk.Button(settings_frame, text="Цвет", command=self.choose_fill_color, width=6)
        self.fill_color_btn.pack(side=tk.LEFT)

        # Настройки насыщенности
        saturation_frame = tk.Frame(settings_frame)
        saturation_frame.pack(side=tk.LEFT, padx=(8, 0))
        tk.Label(saturation_frame, text="Насыщенность:").pack(side=tk.LEFT)
        self.saturation_var = tk.DoubleVar(value=1.0)
        saturation_scale = tk.Scale(saturation_frame, from_=0.0, to=2.0, orient=tk.HORIZONTAL, variable=self.saturation_var, length=100, showvalue=True, resolution=0.1, command=self.update_settings)
        saturation_scale.pack(side=tk.LEFT, padx=(5, 0))

        # Canvas
        if not hasattr(self, 'canvas'):
            self.canvas = tk.Canvas(self.root, width=FIELD_WIDTH, height=FIELD_HEIGHT, bg='black')
            self.canvas.pack()

        self.canvas.bind("<MouseWheel>", self.on_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self.on_mousewheel(type('event', (), {'delta': 120})()))
        self.canvas.bind("<Button-5>", lambda e: self.on_mousewheel(type('event', (), {'delta': -120})()))
        self.canvas.bind("<ButtonPress-1>", self.on_button_press)
        self.canvas.bind("<B1-Motion>", self.on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_button_release)
        # Добавляем обработку правой кнопки мыши для стирания
        self.canvas.bind("<ButtonPress-3>", self.on_right_button_press)
        self.canvas.bind("<B3-Motion>", self.on_right_mouse_move)
        self.canvas.bind("<ButtonRelease-3>", self.on_right_button_release)

    def update_brush_from_scale(self, val=None):
        self.brush_size = self.brush_size_var.get()

    def choose_brush_color(self):
        color = colorchooser.askcolor(color=self._rgb_to_hex(self.brush_color))
        if color[0]:
            self.brush_color = tuple(map(int, color[0]))
        self.eraser_mode = False

    def toggle_eraser(self):
        self.eraser_mode = self.eraser_var.get()

    def toggle_fill_color(self):
        self.fill_empty = self.fill_var.get()

    def choose_fill_color(self):
        color = colorchooser.askcolor(color=self._rgb_to_hex(self.fill_color))
        if color[0]:
            self.fill_color = tuple(map(int, color[0]))
        self.update_settings()

    def _rgb_to_hex(self, rgb):
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

    def update_settings(self, event=None):
        try:
            val = int(self.delay_var.get())
            if val < 10: val = 10
            elif val > 1000: val = 1000
            self.custom_delay = val
            self.delay_var.set(str(val))
        except:
            self.delay_var.set(str(self.custom_delay))

        try:
            s = int(self.sample_var.get())
            if s < 1: s = 1
            elif s > 10: s = 10  # ← ОГРАНИЧЕНИЕ ДО 10
            self.sample_size = s
            self.sample_var.set(str(s))
        except:
            self.sample_var.set(str(self.sample_size))

        # Обновляем насыщенность
        try:
            sat = float(self.saturation_var.get())
            if sat < 0.0: sat = 0.0
            elif sat > 2.0: sat = 2.0
            self.saturation = sat
            self.saturation_var.set(sat)
        except:
            self.saturation_var.set(1.0)
            self.saturation = 1.0

        self.ignore_original_delay = self.ignore_delay_var.get()
        self.loop_preview = self.loop_var.get()
        self.fill_empty = self.fill_var.get()

        # Обновляем отображение и overlay немедленно
        if not self.is_animating:
            self.update_display()
            self.draw_overlay()

    def toggle_view_mode(self):
        if self.is_animating:
            return
        self.view_mode = "diodes" if self.view_mode == "grid" else "grid"
        self.draw_overlay()

    def toggle_underlay(self):
        self.show_underlay = not self.show_underlay
        self.update_display()

    def draw_overlay(self):
        if self.is_animating:
            return
        self.canvas.delete("overlay")
        has_content = (self.original_frames or any(layer.getbbox() is not None for layer in self.drawing_layers))

        for cx, cy in DIODE_POSITIONS:
            if not has_content:
                avg = (0, 0, 0)
            else:
                if self.original_frames:
                    img = self.original_frames[0]
                    # Применяем насыщенность к изображению, если не равна 1.0
                    if hasattr(self, 'saturation') and self.saturation != 1.0:
                        enhancer = ImageEnhance.Color(img)
                        img = enhancer.enhance(self.saturation)
                    
                    w_orig, h_orig = img.size
                    img_center_x = FIELD_WIDTH // 2 + self.offset_x
                    img_center_y = FIELD_HEIGHT // 2 + self.offset_y
                    dx = cx - img_center_x
                    dy = cy - img_center_y
                    x_orig = (dx / self.scale) + w_orig / 2
                    y_orig = (dy / self.scale) + h_orig / 2

                    half_sample = self.sample_size // 2
                    if (half_sample <= x_orig < w_orig - half_sample and
                        half_sample <= y_orig < h_orig - half_sample):
                        left = int(x_orig - half_sample)
                        top = int(y_orig - half_sample)
                        right = int(x_orig + half_sample)
                        bottom = int(y_orig + half_sample)
                        region = img.crop((left, top, right, bottom))
                        pixels = list(region.getdata())
                        avg = (
                            sum(p[0] for p in pixels) // len(pixels),
                            sum(p[1] for p in pixels) // len(pixels),
                            sum(p[2] for p in pixels) // len(pixels)
                        )
                    else:
                        avg = (0, 0, 0)
                else:
                    layer = self.drawing_layers[self.current_layer]
                    # Применяем насыщенность к слою, если не равна 1.0
                    if hasattr(self, 'saturation') and self.saturation != 1.0:
                        enhancer = ImageEnhance.Color(layer)
                        layer = enhancer.enhance(self.saturation)
                    
                    half_sample = self.sample_size // 2
                    if (half_sample <= cx < FIELD_WIDTH - half_sample and
                        half_sample <= cy < FIELD_HEIGHT - half_sample):
                        left = int(cx - half_sample)
                        top = int(cy - half_sample)
                        right = int(cx + half_sample)
                        bottom = int(cy + half_sample)
                        region = layer.crop((left, top, right, bottom))
                        pixels = list(region.getdata())
                        avg = (
                            sum(p[0] for p in pixels) // len(pixels),
                            sum(p[1] for p in pixels) // len(pixels),
                            sum(p[2] for p in pixels) // len(pixels)
                        )
                    else:
                        avg = (0, 0, 0)

                if self.fill_empty and avg == (0, 0, 0):
                    avg = self.fill_color

            # Отображение в зависимости от режима
            r_d = DIODE_SIZE // 2
            if self.view_mode == "grid":
                # Только контур
                self.canvas.create_oval(cx - r_d, cy - r_d, cx + r_d, cy + r_d,
                                        outline='white', fill='', width=1, tags="overlay")
            else:
                # Заполненный круг
                color = self._rgb_to_hex(avg)
                self.canvas.create_oval(cx - r_d, cy - r_d, cx + r_d, cy + r_d,
                                        fill=color, outline='gray20', width=1, tags="overlay")

    def load_image(self):
        if self.is_animating:
            self.stop_animation()
        path = filedialog.askopenfilename(
            title="Выберите изображение или GIF",
            filetypes=[("Изображения", "*.png *.jpg *.jpeg *.bmp *.gif *.tiff")]
        )
        if not path:
            return
        try:
            img = Image.open(path)
            self.original_frames = []
            self.frame_durations = []
            frame_idx = 0
            while True:
                try:
                    frame = img.copy()
                    if frame.mode != 'RGB':
                        frame = frame.convert('RGB')
                    self.original_frames.append(frame)
                    duration = img.info.get('duration', 100)
                    self.frame_durations.append(duration)
                    img.seek(frame_idx + 1)
                    frame_idx += 1
                except EOFError:
                    break

            self.scale = 1.0
            self.offset_x = 0
            self.offset_y = 0
            self.update_display()
            self.update_status(f"Загружено {len(self.original_frames)} кадр(ов)")
        except Exception as e:
            self.update_status(f"Ошибка загрузки: {str(e)}")

    def update_display(self):
        if self.is_animating:
            return
        self.canvas.delete("image")
        if self.original_frames:
            img = self.original_frames[0]
            w, h = img.size
            scaled_w = int(w * self.scale)
            scaled_h = int(h * self.scale)
            if scaled_w <= 0 or scaled_h <= 0:
                return
            scaled_img = img.resize((scaled_w, scaled_h), Image.LANCZOS)
            self.display_photo = ImageTk.PhotoImage(scaled_img)
            img_center_x = FIELD_WIDTH // 2 + self.offset_x
            img_center_y = FIELD_HEIGHT // 2 + self.offset_y
            x = img_center_x - scaled_w // 2
            y = img_center_y - scaled_h // 2
            self.canvas.create_image(x, y, anchor="nw", image=self.display_photo, tags="image")
            self.canvas.lower("image")
        else:
            # Создаём изображение с подложкой, если нужно
            base_img = self.drawing_layers[self.current_layer].copy()
            if self.show_underlay and self.current_layer > 0:
                underlay = self.drawing_layers[self.current_layer - 1]
                # Наложение с прозрачностью 50%
                base_img = Image.blend(underlay, base_img, alpha=0.5)
            self.display_photo = ImageTk.PhotoImage(base_img)
            self.canvas.create_image(FIELD_WIDTH//2, FIELD_HEIGHT//2, image=self.display_photo, tags="image")
            self.canvas.lower("image")
        self.draw_overlay()

    def clear_current_layer(self):
        self.drawing_layers[self.current_layer] = Image.new('RGB', (FIELD_WIDTH, FIELD_HEIGHT), (0, 0, 0))
        # Очищаем историю для текущего слоя
        if 0 <= self.current_layer < len(self.layer_history):
            self.layer_history[self.current_layer] = []
        self.update_display()
        self.update_status(f"Слой {self.current_layer + 1} очищен")

    def add_empty_layer(self):
        self.drawing_layers.append(Image.new('RGB', (FIELD_WIDTH, FIELD_HEIGHT), (0, 0, 0)))
        # Добавляем новую историю для нового слоя
        if len(self.layer_history) <= len(self.drawing_layers) - 1:
            self.layer_history.append([])
        self.current_layer = len(self.drawing_layers) - 1
        self.update_display()
        self.update_status(f"Добавлен чистый слой {self.current_layer + 1}. Всего: {len(self.drawing_layers)}")

    def save_layer_state(self):
        """Сохраняет текущее состояние слоя в историю"""
        if 0 <= self.current_layer < len(self.layer_history):
            # Сохраняем копию текущего слоя
            current_layer_copy = self.drawing_layers[self.current_layer].copy()
            self.layer_history[self.current_layer].append(current_layer_copy)
            
            # Ограничиваем размер истории
            if len(self.layer_history[self.current_layer]) > self.max_history:
                self.layer_history[self.current_layer].pop(0)

    def undo_layer(self):
        """Отменяет последнее действие на текущем слое"""
        if 0 <= self.current_layer < len(self.layer_history):
            if self.layer_history[self.current_layer]:
                # Восстанавливаем предыдущее состояние слоя
                prev_state = self.layer_history[self.current_layer].pop()
                self.drawing_layers[self.current_layer] = prev_state.copy()
                self.update_display()
                self.update_status(f"Отменено действие на слое {self.current_layer + 1}")
            else:
                self.update_status("Нет действий для отмены на этом слое")

    def mirror_layer(self):
        """Отражает текущий слой по горизонтали"""
        if 0 <= self.current_layer < len(self.drawing_layers):
            # Сохраняем состояние перед отражением
            self.save_layer_state()
            # Отражаем изображение по горизонтали
            self.drawing_layers[self.current_layer] = self.drawing_layers[self.current_layer].transpose(Image.FLIP_LEFT_RIGHT)
            self.update_display()
            self.update_status(f"Слой {self.current_layer + 1} отражен по горизонтали")

    def rotate_layer(self):
        """Поворачивает текущий слой на 90 градусов по часовой стрелке"""
        if 0 <= self.current_layer < len(self.drawing_layers):
            # Сохраняем состояние перед поворотом
            self.save_layer_state()
            # Поворачиваем изображение на 90 градусов по часовой стрелке
            self.drawing_layers[self.current_layer] = self.drawing_layers[self.current_layer].transpose(Image.ROTATE_270)
            self.update_display()
            self.update_status(f"Слой {self.current_layer + 1} повернут на 90° по часовой стрелке")

    def _process_frames_for_output(self, frames):
        output_frames = []
        half_sample = self.sample_size // 2

        for img in frames:
            # Применяем насыщенность к изображению, если не равна 1.0
            if hasattr(self, 'saturation') and self.saturation != 1.0:
                enhancer = ImageEnhance.Color(img)
                img = enhancer.enhance(self.saturation)

            result = Image.new('RGB', (FIELD_WIDTH, FIELD_HEIGHT), (0, 0, 0))
            draw = ImageDraw.Draw(result)

            for cx, cy in DIODE_POSITIONS:
                if self.original_frames:
                    w_orig, h_orig = img.size
                    img_center_x = FIELD_WIDTH // 2 + self.offset_x
                    img_center_y = FIELD_HEIGHT // 2 + self.offset_y
                    dx = cx - img_center_x
                    dy = cy - img_center_y
                    x_orig = (dx / self.scale) + w_orig / 2
                    y_orig = (dy / self.scale) + h_orig / 2

                    if (half_sample <= x_orig < w_orig - half_sample and
                        half_sample <= y_orig < h_orig - half_sample):
                        left = int(x_orig - half_sample)
                        top = int(y_orig - half_sample)
                        right = int(x_orig + half_sample)
                        bottom = int(y_orig + half_sample)
                        region = img.crop((left, top, right, bottom))
                        pixels = list(region.getdata())
                        avg = (
                            sum(p[0] for p in pixels) // len(pixels),
                            sum(p[1] for p in pixels) // len(pixels),
                            sum(p[2] for p in pixels) // len(pixels)
                        )
                    else:
                        avg = (0, 0, 0)
                else:
                    if (half_sample <= cx < FIELD_WIDTH - half_sample and
                        half_sample <= cy < FIELD_HEIGHT - half_sample):
                        left = int(cx - half_sample)
                        top = int(cy - half_sample)
                        right = int(cx + half_sample)
                        bottom = int(cy + half_sample)
                        region = img.crop((left, top, right, bottom))
                        pixels = list(region.getdata())
                        avg = (
                            sum(p[0] for p in pixels) // len(pixels),
                            sum(p[1] for p in pixels) // len(pixels),
                            sum(p[2] for p in pixels) // len(pixels)
                        )
                    else:
                        avg = (0, 0, 0)

                if self.fill_empty and avg == (0, 0, 0):
                    avg = self.fill_color

                r_d = DIODE_SIZE // 2
                draw.ellipse((cx - r_d, cy - r_d, cx + r_d, cy + r_d), fill=avg)

            output_frames.append(result)
        return output_frames

    def process_all_frames(self):
        if self.original_frames:
            frames = self.original_frames
        else:
            # Обрабатываем только текущий слой, а не все слои
            if self.drawing_layers[self.current_layer].getbbox() is None:
                self.update_status("Нет данных для обработки на текущем слое!")
                return
            frames = [self.drawing_layers[self.current_layer]]

        self.result_frames = self._process_frames_for_output(frames)
        if self.result_frames:
            self.display_photo = ImageTk.PhotoImage(self.result_frames[0])
            self.canvas.delete("all")
            self.canvas.create_image(FIELD_WIDTH // 2, FIELD_HEIGHT // 2, image=self.display_photo)
            # Обновляем overlay, чтобы он не перекрывал изображение
            self.draw_overlay()
            self.update_status(f"Обработано {len(self.result_frames)} кадр(ов)")
        else:
            self.update_status("Не удалось обработать кадры!")

    def preview_animation(self):
        self.stop_animation()
        if self.original_frames:
            frames = self.original_frames
        else:
            # Обрабатываем только текущий слой, а не все слои
            if self.drawing_layers[self.current_layer].getbbox() is None:
                self.update_status("Нет данных для предпросмотра на текущем слое!")
                return
            frames = [self.drawing_layers[self.current_layer]]

        temp_frames = self._process_frames_for_output(frames)

        if self.ignore_original_delay:
            durations = [self.custom_delay] * len(temp_frames)
        else:
            if self.original_frames and len(self.frame_durations) == len(temp_frames):
                durations = self.frame_durations
            else:
                durations = [self.custom_delay] * len(temp_frames)

        self.is_animating = True
        self.anim_frames = temp_frames
        self.anim_durations = durations
        self.anim_index = 0
        self._animate_frame()

    def _animate_frame(self):
        if not self.is_animating or not self.anim_frames:
            return

        frame = self.anim_frames[self.anim_index]
        self.display_photo = ImageTk.PhotoImage(frame)
        self.canvas.delete("all")
        self.canvas.create_image(FIELD_WIDTH // 2, FIELD_HEIGHT // 2, image=self.display_photo)

        delay = self.anim_durations[self.anim_index]
        self.anim_index += 1

        if self.anim_index >= len(self.anim_frames):
            if self.loop_preview:
                self.anim_index = 0
                self.anim_after_id = self.root.after(delay, self._animate_frame)
            else:
                self.anim_after_id = self.root.after(delay, self.stop_animation)
        else:
            self.anim_after_id = self.root.after(delay, self._animate_frame)

    def stop_animation(self):
        if self.anim_after_id:
            self.root.after_cancel(self.anim_after_id)
            self.anim_after_id = None
        self.is_animating = False
        self.update_display()
        self.update_status("Анимация остановлена")

    def save_result(self):
        if not self.result_frames:
            self.update_status("Сначала обработайте изображение (кнопка 2)!")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".gif",
            filetypes=[("GIF", "*.gif"), ("PNG", "*.png")]
        )
        if not path:
            return

        try:
            if len(self.result_frames) == 1:
                ext = os.path.splitext(path)[1].lower()
                if ext in ('.png', '.jpg', '.jpeg'):
                    self.result_frames[0].save(path)
                else:
                    self.result_frames[0].save(path.replace('.gif', '.png'))
            else:
                if self.ignore_original_delay:
                    durations = [self.custom_delay] * len(self.result_frames)
                else:
                    if len(self.frame_durations) == len(self.result_frames):
                        durations = self.frame_durations
                    else:
                        durations = [self.custom_delay] * len(self.result_frames)
                self.result_frames[0].save(
                    path,
                    save_all=True,
                    append_images=self.result_frames[1:],
                    duration=durations,
                    loop=0
                )
            self.update_status(f"Сохранено: {path}")
        except Exception as e:
            self.update_status(f"Ошибка сохранения: {str(e)}")

    # === Обработчики мыши ===
    def on_mousewheel(self, event):
        if (not self.original_frames) or self.is_animating:
            return
        factor = 1.1
        if event.delta < 0:
            factor = 1 / factor
        self.scale *= factor
        self.scale = max(0.02, min(self.scale, 20.0))
        self.update_display()

    def on_button_press(self, event):
        if self.is_animating:
            self.stop_animation()
            return
        if not self.original_frames:
            self.drawing = True
            self.last_x = event.x
            self.last_y = event.y
            # Сохраняем состояние слоя перед рисованием
            self.save_layer_state()
            draw_obj = ImageDraw.Draw(self.drawing_layers[self.current_layer])
            color = (0, 0, 0) if self.eraser_mode else self.brush_color
            draw_obj.ellipse(
                (event.x - self.brush_size, event.y - self.brush_size,
                 event.x + self.brush_size, event.y + self.brush_size),
                fill=color, outline=None
            )
            self.update_display()
        else:
            self.dragging = True
            self.last_x = event.x
            self.last_y = event.y

    def on_mouse_move(self, event):
        if self.is_animating:
            return
        if not self.original_frames and self.drawing:
            draw_obj = ImageDraw.Draw(self.drawing_layers[self.current_layer])
            color = (0, 0, 0) if self.eraser_mode else self.brush_color
            draw_obj.line(
                (self.last_x, self.last_y, event.x, event.y),
                fill=color, width=self.brush_size*2
            )
            self.last_x = event.x
            self.last_y = event.y
            self.update_display()
        elif self.dragging:
            dx = event.x - self.last_x
            dy = event.y - self.last_y
            self.offset_x += dx
            self.offset_y += dy
            self.last_x = event.x
            self.last_y = event.y
            self.update_display()

    def on_button_release(self, _):
        self.dragging = False
        self.drawing = False

    def on_right_button_press(self, event):
        if self.is_animating:
            self.stop_animation()
            return
        if not self.original_frames:
            self.drawing = True
            self.last_x = event.x
            self.last_y = event.y
            # Сохраняем состояние слоя перед стиранием
            self.save_layer_state()
            # Режим стирания при нажатии правой кнопки
            draw_obj = ImageDraw.Draw(self.drawing_layers[self.current_layer])
            # Стираем (заливаем черным)
            draw_obj.ellipse(
                (event.x - self.brush_size, event.y - self.brush_size,
                 event.x + self.brush_size, event.y + self.brush_size),
                fill=(0, 0, 0), outline=None
            )
            self.update_display()

    def on_right_mouse_move(self, event):
        if self.is_animating:
            return
        if not self.original_frames and self.drawing:
            draw_obj = ImageDraw.Draw(self.drawing_layers[self.current_layer])
            # Стираем (заливаем черным) при движении правой кнопкой
            draw_obj.line(
                (self.last_x, self.last_y, event.x, event.y),
                fill=(0, 0, 0), width=self.brush_size*2
            )
            self.last_x = event.x
            self.last_y = event.y
            self.update_display()

    def on_right_button_release(self, _):
        self.drawing = False

# === Запуск ===
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Диодная матрица — Улучшенная версия")
    root.resizable(False, False)
    app = App(root)
    root.mainloop()