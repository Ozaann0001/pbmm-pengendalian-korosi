import os

# File kecil bisa mengembang menjadi gambar raksasa. Batas ini dibaca OpenCV saat pertama di-import.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(120_000_000))
