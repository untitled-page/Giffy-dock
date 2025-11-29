import sys
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QSlider, QFileDialog, QCheckBox, QGroupBox, QGridLayout,
                             QStatusBar, QComboBox, QSpinBox, QDoubleSpinBox, QMenu, QAction, QMenuBar)
from PyQt5.QtGui import QPixmap, QImage, QPainter, QColor, QKeySequence
from PyQt5.QtCore import Qt, QTimer, QSize, QPoint
import cv2
import numpy as np
from PIL import Image, ImageSequence, ImageQt

class LEDMatrixProcessor(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GIP - LED Matrix Image Processor")
        self.setGeometry(100, 100, 1200, 800)

        # Central widget and main layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # Mode selection
        mode_layout = QHBoxLayout()
        self.image_mode_btn = QPushButton("Image/GIF Mode")
        self.drawing_mode_btn = QPushButton("Drawing Mode")
        self.image_mode_btn.setCheckable(True)
        self.drawing_mode_btn.setCheckable(True)
        self.image_mode_btn.setChecked(True)
        
        self.image_mode_btn.clicked.connect(lambda: self.switch_mode('image'))
        self.drawing_mode_btn.clicked.connect(lambda: self.switch_mode('drawing'))
        
        mode_layout.addWidget(self.image_mode_btn)
        mode_layout.addWidget(self.drawing_mode_btn)
        main_layout.addLayout(mode_layout)

        # Main content area
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        main_layout.addWidget(self.content_widget)

        # Initialize both modes
        self.init_image_mode()
        self.init_drawing_mode()
        
        # Set initial mode
        self.current_mode = 'image'
        self.show_image_mode()

        # Initialize variables
        self.original_image = None
        self.current_image = None
        self.gif_frames = []
        self.gif_delays = []
        self.current_frame_index = 0
        self.is_playing = False
        self.play_timer = QTimer()
        self.play_timer.timeout.connect(self.next_frame)
        
        self.drawing_image = None
        self.drawing_pixmap = None
        self.last_point = None
        self.drawing = False
        self.brush_size = 5
        self.brush_color = QColor(255, 255, 255)
        self.eraser_mode = False
        self.rotation_angle = 0

        # Hotkey setup
        self.setup_hotkeys()

    def setup_hotkeys(self):
        """Setup keyboard shortcuts"""
        # Arrow keys for moving image (handled in keyPressEvent)
        self.move_step_normal = 10
        self.move_step_ctrl = 5
        self.move_step_shift = 1

    def keyPressEvent(self, event):
        """Handle keyboard shortcuts"""
        if self.current_mode == 'image' and self.current_image is not None:
            # Determine move step based on modifiers
            if event.modifiers() & Qt.ControlModifier:
                move_step = self.move_step_ctrl
            elif event.modifiers() & Qt.ShiftModifier:
                move_step = self.move_step_shift
            else:
                move_step = self.move_step_normal

            # Move image based on arrow keys
            if event.key() == Qt.Key_Left:
                self.move_image(-move_step, 0)
            elif event.key() == Qt.Key_Right:
                self.move_image(move_step, 0)
            elif event.key() == Qt.Key_Up:
                self.move_image(0, -move_step)
            elif event.key() == Qt.Key_Down:
                self.move_image(0, move_step)
            elif event.key() == Qt.Key_R:
                # Rotate image
                self.rotate_image(90)
            elif event.key() == Qt.Key_Plus or event.key() == Qt.Key_Equal:
                # Increase brush size
                self.brush_size = min(self.brush_size + 1, 50)
                self.status_bar.showMessage(f"Brush size: {self.brush_size}")
            elif event.key() == Qt.Key_Minus:
                # Decrease brush size
                self.brush_size = max(self.brush_size - 1, 1)
                self.status_bar.showMessage(f"Brush size: {self.brush_size}")
        
        super().keyPressEvent(event)

    def move_image(self, dx, dy):
        """Move the displayed image by dx, dy pixels"""
        if self.original_image:
            # Convert QImage to OpenCV format for manipulation
            img = self.qimage_to_cv2(self.original_image)
            
            # Create transformation matrix for translation
            M = np.float32([[1, 0, dx], [0, 1, dy]])
            
            # Apply translation
            translated_img = cv2.warpAffine(img, M, (img.shape[1], img.shape[0]))
            
            # Convert back to QImage
            self.original_image = self.cv2_to_qimage(translated_img)
            self.current_image = self.original_image.copy()
            
            # Update display
            self.update_display()
            self.status_bar.showMessage(f"Image moved by ({dx}, {dy})")

    def rotate_image(self, angle):
        """Rotate the current image by specified angle"""
        if self.original_image:
            self.rotation_angle = (self.rotation_angle + angle) % 360
            
            # Convert QImage to OpenCV format for manipulation
            img = self.qimage_to_cv2(self.original_image)
            
            # Get image dimensions
            height, width = img.shape[:2]
            center = (width // 2, height // 2)
            
            # Get rotation matrix
            rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
            
            # Apply rotation
            rotated_img = cv2.warpAffine(img, rotation_matrix, (width, height))
            
            # Convert back to QImage
            self.original_image = self.cv2_to_qimage(rotated_img)
            self.current_image = self.original_image.copy()
            
            # Update display
            self.update_display()
            self.status_bar.showMessage(f"Image rotated by {angle}° (total: {self.rotation_angle}°)")

    def init_image_mode(self):
        """Initialize image/GIF processing mode"""
        self.image_mode_widget = QWidget()
        image_layout = QVBoxLayout(self.image_mode_widget)

        # Image display
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(400, 300)
        self.image_label.setStyleSheet("border: 1px solid gray;")
        image_layout.addWidget(self.image_label)

        # Controls for image mode
        controls_layout = QHBoxLayout()

        # Load button
        self.load_btn = QPushButton("Load Image/GIF")
        self.load_btn.clicked.connect(self.load_image)
        controls_layout.addWidget(self.load_btn)

        # Play/Pause button for GIFs
        self.play_btn = QPushButton("Play")
        self.play_btn.clicked.connect(self.toggle_play)
        self.play_btn.setEnabled(False)
        controls_layout.addWidget(self.play_btn)

        # Frame slider for GIFs
        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.valueChanged.connect(self.change_frame)
        self.frame_slider.setEnabled(False)
        controls_layout.addWidget(self.frame_slider)

        image_layout.addLayout(controls_layout)

        # Image processing controls
        processing_group = QGroupBox("Image Processing")
        processing_layout = QGridLayout(processing_group)

        # Brightness
        brightness_label = QLabel("Brightness:")
        self.brightness_slider = QSlider(Qt.Horizontal)
        self.brightness_slider.setRange(-100, 100)
        self.brightness_slider.setValue(0)
        self.brightness_slider.valueChanged.connect(self.apply_filters)
        processing_layout.addWidget(brightness_label, 0, 0)
        processing_layout.addWidget(self.brightness_slider, 0, 1)

        # Contrast
        contrast_label = QLabel("Contrast:")
        self.contrast_slider = QSlider(Qt.Horizontal)
        self.contrast_slider.setRange(0, 200)
        self.contrast_slider.setValue(100)
        self.contrast_slider.valueChanged.connect(self.apply_filters)
        processing_layout.addWidget(contrast_label, 1, 0)
        processing_layout.addWidget(self.contrast_slider, 1, 1)

        # Matrix size controls
        width_label = QLabel("Matrix Width:")
        self.width_spinbox = QSpinBox()
        self.width_spinbox.setRange(1, 1000)
        self.width_spinbox.setValue(32)
        self.width_spinbox.valueChanged.connect(self.apply_filters)
        processing_layout.addWidget(width_label, 2, 0)
        processing_layout.addWidget(self.width_spinbox, 2, 1)

        height_label = QLabel("Matrix Height:")
        self.height_spinbox = QSpinBox()
        self.height_spinbox.setRange(1, 1000)
        self.height_spinbox.setValue(32)
        self.height_spinbox.valueChanged.connect(self.apply_filters)
        processing_layout.addWidget(height_label, 3, 0)
        processing_layout.addWidget(self.height_spinbox, 3, 1)

        # Color depth
        color_depth_label = QLabel("Color Depth (bits):")
        self.color_depth_combo = QComboBox()
        self.color_depth_combo.addItems(["1", "2", "4", "8"])
        self.color_depth_combo.setCurrentIndex(3)  # 8-bit default
        self.color_depth_combo.currentTextChanged.connect(self.apply_filters)
        processing_layout.addWidget(color_depth_label, 4, 0)
        processing_layout.addWidget(self.color_depth_combo, 4, 1)

        # Force delay
        force_delay_label = QLabel("Force delay (ms):")
        self.force_delay_spinbox = QSpinBox()
        self.force_delay_spinbox.setRange(0, 10000)
        self.force_delay_spinbox.setValue(100)
        processing_layout.addWidget(force_delay_label, 5, 0)
        processing_layout.addWidget(self.force_delay_spinbox, 5, 1)

        # Force delay checkbox
        self.force_delay_checkbox = QCheckBox("Force delay (overrides GIF timing)")
        processing_layout.addWidget(self.force_delay_checkbox, 6, 0, 1, 2)

        image_layout.addWidget(processing_group)

    def init_drawing_mode(self):
        """Initialize drawing mode"""
        self.drawing_mode_widget = QWidget()
        drawing_layout = QVBoxLayout(self.drawing_mode_widget)

        # Drawing canvas
        self.drawing_label = QLabel()
        self.drawing_label.setAlignment(Qt.AlignCenter)
        self.drawing_label.setMinimumSize(400, 300)
        self.drawing_label.setStyleSheet("border: 1px solid gray;")
        self.drawing_label.mousePressEvent = self.drawing_mouse_press
        self.drawing_label.mouseMoveEvent = self.drawing_mouse_move
        self.drawing_label.mouseReleaseEvent = self.drawing_mouse_release
        drawing_layout.addWidget(self.drawing_label)

        # Drawing controls
        drawing_controls_layout = QHBoxLayout()

        # Brush size
        brush_size_label = QLabel("Brush Size:")
        self.brush_size_slider = QSlider(Qt.Horizontal)
        self.brush_size_slider.setRange(1, 50)
        self.brush_size_slider.setValue(5)
        self.brush_size_slider.valueChanged.connect(self.change_brush_size)
        drawing_controls_layout.addWidget(brush_size_label)
        drawing_controls_layout.addWidget(self.brush_size_slider)

        # Brush color
        self.color_btn = QPushButton("Brush Color")
        self.color_btn.clicked.connect(self.choose_color)
        drawing_controls_layout.addWidget(self.color_btn)

        # Eraser
        self.eraser_checkbox = QCheckBox("Eraser")
        self.eraser_checkbox.stateChanged.connect(self.toggle_eraser)
        drawing_controls_layout.addWidget(self.eraser_checkbox)

        # Clear canvas
        self.clear_btn = QPushButton("Clear Canvas")
        self.clear_btn.clicked.connect(self.clear_canvas)
        drawing_controls_layout.addWidget(self.clear_btn)

        drawing_layout.addLayout(drawing_controls_layout)

        # Additional drawing tools
        tools_layout = QHBoxLayout()

        # Predefined colors
        self.red_btn = QPushButton("Red")
        self.red_btn.setStyleSheet("background-color: red; color: white;")
        self.red_btn.clicked.connect(lambda: self.set_brush_color(QColor(255, 0, 0)))
        tools_layout.addWidget(self.red_btn)

        self.green_btn = QPushButton("Green")
        self.green_btn.setStyleSheet("background-color: green; color: white;")
        self.green_btn.clicked.connect(lambda: self.set_brush_color(QColor(0, 255, 0)))
        tools_layout.addWidget(self.green_btn)

        self.blue_btn = QPushButton("Blue")
        self.blue_btn.setStyleSheet("background-color: blue; color: white;")
        self.blue_btn.clicked.connect(lambda: self.set_brush_color(QColor(0, 0, 255)))
        tools_layout.addWidget(self.blue_btn)

        self.white_btn = QPushButton("White")
        self.white_btn.setStyleSheet("background-color: white; border: 1px solid black;")
        self.white_btn.clicked.connect(lambda: self.set_brush_color(QColor(255, 255, 255)))
        tools_layout.addWidget(self.white_btn)

        self.black_btn = QPushButton("Black")
        self.black_btn.setStyleSheet("background-color: black; color: white;")
        self.black_btn.clicked.connect(lambda: self.set_brush_color(QColor(0, 0, 0)))
        tools_layout.addWidget(self.black_btn)

        drawing_layout.addLayout(tools_layout)

    def switch_mode(self, mode):
        """Switch between image and drawing modes"""
        if mode == 'image':
            self.current_mode = 'image'
            self.show_image_mode()
            self.image_mode_btn.setChecked(True)
            self.drawing_mode_btn.setChecked(False)
        else:
            self.current_mode = 'drawing'
            self.show_drawing_mode()
            self.image_mode_btn.setChecked(False)
            self.drawing_mode_btn.setChecked(True)

    def show_image_mode(self):
        """Show image processing mode"""
        self.content_layout.addWidget(self.image_mode_widget)
        self.drawing_mode_widget.setParent(None)
        self.status_bar.showMessage("Image/GIF Mode - Load and process images or GIFs")

    def show_drawing_mode(self):
        """Show drawing mode"""
        self.content_layout.addWidget(self.drawing_mode_widget)
        self.image_mode_widget.setParent(None)
        self.status_bar.showMessage("Drawing Mode - Draw directly on the canvas")
        self.init_drawing_surface()

    def init_drawing_surface(self):
        """Initialize the drawing surface"""
        if self.drawing_image is None:
            width = self.width_spinbox.value()
            height = self.height_spinbox.value()
            self.drawing_image = QImage(width, height, QImage.Format_RGB32)
            self.drawing_image.fill(Qt.black)
        
        self.update_drawing_display()

    def update_drawing_display(self):
        """Update the drawing display"""
        if self.drawing_image:
            self.drawing_pixmap = QPixmap.fromImage(self.drawing_image)
            self.drawing_label.setPixmap(self.drawing_pixmap.scaled(
                self.drawing_label.width(), self.drawing_label.height(),
                Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def drawing_mouse_press(self, event):
        """Handle mouse press in drawing mode"""
        if event.button() == Qt.LeftButton:
            self.last_point = event.pos()
            self.drawing = True
        elif event.button() == Qt.RightButton:
            # Right click acts as eraser
            self.eraser_mode = True
            self.last_point = event.pos()
            self.drawing = True

    def drawing_mouse_move(self, event):
        """Handle mouse move in drawing mode"""
        if self.drawing and self.last_point:
            painter = QPainter(self.drawing_image)
            painter.setPen(self.get_current_pen())
            painter.drawLine(self.last_point, event.pos())
            self.last_point = event.pos()
            painter.end()
            self.update_drawing_display()

    def drawing_mouse_release(self, event):
        """Handle mouse release in drawing mode"""
        if self.drawing:
            self.drawing = False
            self.last_point = None
            self.eraser_mode = False  # Reset eraser mode when mouse is released

    def get_current_pen(self):
        """Get the current pen based on brush settings"""
        from PyQt5.QtGui import QPen
        pen = QPen()
        pen.setWidth(self.brush_size)
        
        if self.eraser_mode:
            pen.setColor(Qt.black)
        else:
            pen.setColor(self.brush_color)
        
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        return pen

    def change_brush_size(self, value):
        """Change brush size"""
        self.brush_size = value
        self.status_bar.showMessage(f"Brush size: {self.brush_size}")

    def choose_color(self):
        """Open color dialog to choose brush color"""
        from PyQt5.QtWidgets import QColorDialog
        color = QColorDialog.getColor()
        if color.isValid():
            self.brush_color = color
            self.status_bar.showMessage(f"Brush color changed to {color.name()}")

    def set_brush_color(self, color):
        """Set brush color directly"""
        self.brush_color = color
        self.eraser_checkbox.setChecked(False)  # Uncheck eraser when setting color
        self.status_bar.showMessage(f"Brush color changed to {color.name()}")

    def toggle_eraser(self, state):
        """Toggle eraser mode"""
        self.eraser_mode = state == Qt.Checked

    def clear_canvas(self):
        """Clear the drawing canvas"""
        if self.drawing_image:
            self.drawing_image.fill(Qt.black)
            self.update_drawing_display()
            self.status_bar.showMessage("Canvas cleared")

    def load_image(self):
        """Load an image or GIF file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open Image/GIF", "", "Image Files (*.png *.jpg *.jpeg *.bmp *.gif)")
        
        if file_path:
            if file_path.lower().endswith('.gif'):
                self.load_gif(file_path)
            else:
                self.load_static_image(file_path)
            
            self.status_bar.showMessage(f"Loaded: {os.path.basename(file_path)}")

    def load_static_image(self, path):
        """Load a static image"""
        self.original_image = QImage(path)
        if not self.original_image.isNull():
            self.current_image = self.original_image.copy()
            self.rotation_angle = 0  # Reset rotation when loading new image
            self.update_display()
            self.play_btn.setEnabled(False)
            self.frame_slider.setEnabled(False)
            self.gif_frames = []
            self.gif_delays = []

    def load_gif(self, path):
        """Load a GIF file"""
        # Use PIL to properly handle GIF frames and delays
        pil_img = Image.open(path)
        
        self.gif_frames = []
        self.gif_delays = []
        
        # Extract all frames and their delays
        for frame in ImageSequence.Iterator(pil_img):
            # Convert PIL image to QImage
            frame_rgb = frame.convert('RGB')
            data = frame_rgb.tobytes('raw', 'RGB')
            qimage = QImage(data, frame_rgb.size[0], frame_rgb.size[1], QImage.Format_RGB888)
            self.gif_frames.append(qimage)
            
            # Get the delay for this frame
            delay = frame.info.get('duration', 100)  # Default to 100ms if no duration
            self.gif_delays.append(delay)
        
        if self.gif_frames:
            self.original_image = self.gif_frames[0].copy()
            self.current_image = self.gif_frames[0].copy()
            self.rotation_angle = 0  # Reset rotation when loading new GIF
            self.current_frame_index = 0
            
            # Update slider
            self.frame_slider.setRange(0, len(self.gif_frames) - 1)
            self.frame_slider.setValue(0)
            
            self.update_display()
            self.play_btn.setEnabled(True)
            self.frame_slider.setEnabled(True)

    def toggle_play(self):
        """Toggle GIF playback"""
        if not self.gif_frames:
            return
            
        self.is_playing = not self.is_playing
        
        if self.is_playing:
            self.play_btn.setText("Pause")
            # Use the delay from the current frame, or force delay if checkbox is checked
            if self.force_delay_checkbox.isChecked():
                delay = self.force_delay_spinbox.value()
            else:
                delay = self.gif_delays[self.current_frame_index]
            self.play_timer.start(delay)
        else:
            self.play_btn.setText("Play")
            self.play_timer.stop()

    def next_frame(self):
        """Show next frame in GIF"""
        if not self.gif_frames:
            return
            
        self.current_frame_index = (self.current_frame_index + 1) % len(self.gif_frames)
        self.current_image = self.gif_frames[self.current_frame_index].copy()
        
        # Apply current filters
        self.apply_filters()
        
        # Update slider position
        self.frame_slider.setValue(self.current_frame_index)
        
        # Update timer with new delay if not using forced delay
        if not self.force_delay_checkbox.isChecked():
            self.play_timer.stop()
            self.play_timer.start(self.gif_delays[self.current_frame_index])

    def change_frame(self, value):
        """Change to specific frame"""
        if not self.gif_frames or value < 0 or value >= len(self.gif_frames):
            return
            
        self.current_frame_index = value
        self.current_image = self.gif_frames[self.current_frame_index].copy()
        
        # Apply current filters
        self.apply_filters()
        
        # If not playing, update the display
        if not self.is_playing:
            self.update_display()

    def apply_filters(self):
        """Apply all current filters to the image"""
        if self.current_image is None:
            return
            
        # Start with the original image
        processed_img = self.current_image.copy()
        
        # Apply brightness and contrast
        brightness = self.brightness_slider.value()
        contrast = self.contrast_slider.value() / 100.0
        
        # Convert to OpenCV format for processing
        img_cv = self.qimage_to_cv2(processed_img)
        
        # Apply brightness and contrast
        img_cv = cv2.convertScaleAbs(img_cv, alpha=contrast, beta=brightness)
        
        # Resize to matrix dimensions
        target_width = self.width_spinbox.value()
        target_height = self.height_spinbox.value()
        img_cv_resized = cv2.resize(img_cv, (target_width, target_height), interpolation=cv2.INTER_NEAREST)
        
        # Apply color depth reduction
        color_depth = int(self.color_depth_combo.currentText())
        if color_depth < 8:
            levels = 2 ** color_depth
            div_factor = 256 // levels
            img_cv_resized = (img_cv_resized // div_factor) * div_factor
        
        # Convert back to QImage
        processed_img = self.cv2_to_qimage(img_cv_resized)
        
        # Update display
        self.current_image = processed_img
        self.update_display()

    def update_display(self):
        """Update the image display"""
        if self.current_image:
            # Scale image to fit the label while maintaining aspect ratio
            pixmap = QPixmap.fromImage(self.current_image)
            scaled_pixmap = pixmap.scaled(
                self.image_label.width(), self.image_label.height(),
                Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.image_label.setPixmap(scaled_pixmap)

    def qimage_to_cv2(self, qimg):
        """Convert QImage to OpenCV format"""
        qimg = qimg.convertToFormat(QImage.Format_RGB888)
        width = qimg.width()
        height = qimg.height()
        ptr = qimg.bits()
        ptr.setsize(height * width * 3)
        arr = np.array(ptr).reshape((height, width, 3))
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)

    def cv2_to_qimage(self, cv_img):
        """Convert OpenCV format to QImage"""
        cv_img = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        height, width, channel = cv_img.shape
        bytes_per_line = 3 * width
        qimg = QImage(cv_img.data, width, height, bytes_per_line, QImage.Format_RGB888)
        return qimg

def main():
    app = QApplication(sys.argv)
    window = LEDMatrixProcessor()
    window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()