import os
import sys
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QLabel, QListWidget, QFileDialog, QProgressBar, QMessageBox,
    QComboBox, QSlider, QSizePolicy, QTextEdit, QGraphicsView, QGraphicsScene, QGraphicsTextItem, QGraphicsItem, QDialog, QVBoxLayout, QHBoxLayout,QDoubleSpinBox
)
from PySide6.QtCore import Qt, QUrl, QThread, Signal, QSize, QRect
from PySide6.QtGui import QIcon, QPainter, QColor, QPen, QFont
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtMultimediaWidgets import QVideoWidget, QGraphicsVideoItem

import yt_dlp
import math
import logic  # your logic.py file

from logic import transcribe_audio

# Function to get correct path for bundled resources
def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.abspath(relative_path)


class DownloadWorker(QThread):
    progress_update = Signal(int)
    status_update = Signal(str)
    finished = Signal(str, str)

    def __init__(self, url, output_dir, mode="mp4", quality="1080p", threads=0, filename=None):
        super().__init__()
        self.url = url
        self.output_dir = output_dir
        self.filename = filename
        self.mode = mode
        self.quality = quality
        self.threads = threads

    def run(self):
        try:
            if self.mode == "mp3":
                ydl_opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': os.path.join(self.output_dir, self.filename or '%(title)s.%(ext)s'),
                    'progress_hooks': [self.progress_hook],
                    'quiet': True,
                    'no_warnings': True,
                }

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info_dict = ydl.extract_info(self.url, download=True)
                    downloaded_path = ydl.prepare_filename(info_dict)

                self.status_update.emit("Download complete. Converting to MP3...")
                converted_path = os.path.splitext(downloaded_path)[0] + ".mp3"
                success, error_msg = logic.convert_to_mp3(downloaded_path, converted_path, threads=self.threads)

                if success:
                    try:
                        os.remove(downloaded_path)
                    except Exception:
                        pass
                    self.finished.emit(converted_path, "")
                else:
                    self.finished.emit("", f"MP3 conversion failed:\n{error_msg}")

            else:
                quality_map = {
                    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
                    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                    "1440p": "bestvideo[height<=1440]+bestaudio/best[height<=1440]",
                    "2160p": "bestvideo[height<=2160]+bestaudio/best[height<=2160]"
                }

                ydl_opts = {
                    'format': quality_map.get(self.quality, 'bestvideo+bestaudio/best'),
                    'outtmpl': os.path.join(self.output_dir, self.filename or '%(title)s.%(ext)s'),
                    'progress_hooks': [self.progress_hook],
                    'merge_output_format': 'mkv',
                    'quiet': True,
                    'no_warnings': True,
                }

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info_dict = ydl.extract_info(self.url, download=True)
                    downloaded_path = ydl.prepare_filename(info_dict)
                    base, ext = os.path.splitext(downloaded_path)
                    if ext.lower() != '.mkv':
                        downloaded_path = base + '.mkv'

                self.status_update.emit("Download complete. Converting to H264 + AAC...")
                converted_path = os.path.splitext(downloaded_path)[0] + "_converted.mp4"
                success, error_msg = logic.convert_to_h264_aac(downloaded_path, converted_path, threads=self.threads)

                if success:
                    try:
                        os.remove(downloaded_path)
                    except Exception:
                        pass
                    self.finished.emit(converted_path, "")
                else:
                    self.finished.emit("", f"MP4 conversion failed:\n{error_msg}")

        except Exception as e:
            self.finished.emit("", str(e))

    def progress_hook(self, d):
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate')
            if total:
                percent = int(d['downloaded_bytes'] / total * 100)
                self.progress_update.emit(percent)
                self.status_update.emit(f"Downloading: {percent}%")
            else:
                self.status_update.emit(f"Downloading: {d['downloaded_bytes']} bytes")
        elif d['status'] == 'finished':
            self.progress_update.emit(100)
            self.status_update.emit("Download finished, merging video and audio...")


class DownloadTab(QWidget):
    def __init__(self):
        super().__init__()

        self.video_list = []
        self.output_dir = ""
        self.download_mode = "mp4"
        self.selected_quality = "1080p"
        self.ffmpeg_threads = 0

        self.layout = QVBoxLayout()

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste YouTube URL here")

        self.add_button = QPushButton(" Add to Queue")
        self.add_button.setIcon(QIcon(resource_path("icons/download.svg")))
        self.add_button.setIconSize(QSize(24, 24))

        self.output_button = QPushButton(" Select Output Folder")
        self.output_button.setIcon(QIcon(resource_path("icons/folder.svg")))
        self.output_button.setIconSize(QSize(24, 24))

        self.start_button = QPushButton(" Start Downloading")
        self.start_button.setIcon(QIcon(resource_path("icons/play.svg")))
        self.start_button.setIconSize(QSize(24, 24))

        mode_layout = QHBoxLayout()
        self.mp4_button = QPushButton(" MP4 (Video)")
        self.mp4_button.setCheckable(True)
        self.mp4_button.setChecked(True)
        self.mp4_button.setIcon(QIcon(resource_path("icons/video.svg")))
        self.mp4_button.setIconSize(QSize(24, 24))

        self.mp3_button = QPushButton(" MP3 (Audio)")
        self.mp3_button.setCheckable(True)
        self.mp3_button.setIcon(QIcon(resource_path("icons/music.svg")))
        self.mp3_button.setIconSize(QSize(24, 24))

        mode_layout.addWidget(self.mp4_button)
        mode_layout.addWidget(self.mp3_button)

        self.resolution_dropdown = QComboBox()
        self.resolution_dropdown.addItems(["720p", "1080p", "1440p", "2160p"])
        self.resolution_dropdown.setCurrentText("1080p")

        self.threads_slider = QSlider(Qt.Horizontal)
        self.threads_slider.setRange(0, 16)
        self.threads_slider.setValue(0)
        self.threads_label = QLabel("FFmpeg Threads: Auto")

        self.queue_list = QListWidget()
        self.progress_bar = QProgressBar()
        self.status_label = QLabel("Status: Idle")

        self.layout.addWidget(QLabel("YouTube URL:"))
        self.layout.addWidget(self.url_input)

        buttons_layout = QHBoxLayout()
        buttons_layout.addWidget(self.add_button)
        buttons_layout.addWidget(self.output_button)
        buttons_layout.addWidget(self.start_button)
        self.layout.addLayout(buttons_layout)

        self.layout.addLayout(mode_layout)
        self.layout.addWidget(QLabel("Resolution (for MP4):"))
        self.layout.addWidget(self.resolution_dropdown)
        self.layout.addWidget(self.threads_label)
        self.layout.addWidget(self.threads_slider)

        self.layout.addWidget(QLabel("Download Queue:"))
        self.layout.addWidget(self.queue_list)
        self.layout.addWidget(self.progress_bar)
        self.layout.addWidget(self.status_label)
        self.setLayout(self.layout)

        self.add_button.clicked.connect(self.add_to_queue)
        self.output_button.clicked.connect(self.select_output_dir)
        self.start_button.clicked.connect(self.start_queue)
        self.mp4_button.clicked.connect(self.set_mode_mp4)
        self.mp3_button.clicked.connect(self.set_mode_mp3)
        self.threads_slider.valueChanged.connect(self.update_threads)

        self.downloading = False
        self.current_worker = None

    def set_mode_mp4(self):
        self.download_mode = "mp4"
        self.mp4_button.setChecked(True)
        self.mp3_button.setChecked(False)

    def set_mode_mp3(self):
        self.download_mode = "mp3"
        self.mp3_button.setChecked(True)
        self.mp4_button.setChecked(False)

    def update_threads(self, value):
        if value == 0:
            self.ffmpeg_threads = 0
            self.threads_label.setText("FFmpeg Threads: Auto")
        else:
            self.ffmpeg_threads = value
            self.threads_label.setText(f"FFmpeg Threads: {value}")

    def add_to_queue(self):
        url = self.url_input.text().strip()
        if url:
            quality = self.resolution_dropdown.currentText()
            self.video_list.append((url, self.download_mode, quality, self.ffmpeg_threads))
            self.queue_list.addItem(f"{url} [{self.download_mode.upper()} {quality if self.download_mode == 'mp4' else ''}]")
            self.url_input.clear()
        else:
            QMessageBox.warning(self, "Input Error", "Please enter a valid YouTube URL.")

    def select_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if folder:
            self.output_dir = folder

    def start_queue(self):
        if not self.video_list:
            QMessageBox.warning(self, "Queue Empty", "Please add at least one video URL to the queue.")
            return
        if not self.output_dir:
            QMessageBox.warning(self, "Output Folder", "Please select an output folder.")
            return
        if self.downloading:
            QMessageBox.information(self, "Downloading", "Download already in progress.")
            return

        self.downloading = True
        self.process_next()

    def process_next(self):
        if not self.video_list:
            self.status_label.setText("Status: All downloads complete.")
            self.progress_bar.setValue(0)
            self.downloading = False
            return

        current_url, mode, quality, threads = self.video_list.pop(0)
        self.queue_list.takeItem(0)

        self.current_worker = DownloadWorker(current_url, self.output_dir, mode=mode, quality=quality, threads=threads)
        self.current_worker.progress_update.connect(self.progress_bar.setValue)
        self.current_worker.status_update.connect(self.status_label.setText)
        self.current_worker.finished.connect(self.download_finished)
        self.current_worker.start()

    def download_finished(self, filepath, error):
        if error:
            QMessageBox.critical(self, "Download Error", error)
            self.status_label.setText("Status: Error occurred.")
            self.progress_bar.setValue(0)
            self.downloading = False
        else:
            self.status_label.setText(f"Downloaded and converted: {filepath}")
            self.progress_bar.setValue(100)
            self.process_next()


class EditTab(QWidget):
    def __init__(self):
        super().__init__()

        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)

        self.video_widget = QVideoWidget()
        self.media_player.setVideoOutput(self.video_widget)

        self.load_button = QPushButton(" Load Video")
        self.load_button.setIcon(QIcon(resource_path("icons/folder.svg")))
        self.load_button.setIconSize(QSize(24, 24))

        self.play_pause_button = QPushButton(" Play")
        self.play_pause_button.setIcon(QIcon(resource_path("icons/play.svg")))
        self.play_pause_button.setIconSize(QSize(24, 24))

        self.timeline_slider = QSlider(Qt.Horizontal)
        self.timeline_slider.setRange(0, 0)

        # timeline label for current / total
        self.timeline_label = QLabel("00:00 / 00:00")
        self.timeline_label.setAlignment(Qt.AlignCenter)

        self.in_button = QPushButton(" Set IN")
        self.in_button.setIcon(QIcon(resource_path("icons/play.svg")))
        self.in_button.setIconSize(QSize(24, 24))

        self.out_button = QPushButton(" Set OUT")
        self.out_button.setIcon(QIcon(resource_path("icons/pause.svg")))
        self.out_button.setIconSize(QSize(24, 24))

        self.cut_button = QPushButton(" Cut Video")
        self.cut_button.setIcon(QIcon(resource_path("icons/scissors.svg")))
        self.cut_button.setIconSize(QSize(24, 24))

        self.export_button = QPushButton(" Export Cut")
        self.export_button.setIcon(QIcon(resource_path("icons/download.svg")))
        self.export_button.setIconSize(QSize(24, 24))

        self.trim_start_button = QPushButton(" Trim Start")
        self.trim_start_button.setIcon(QIcon(resource_path("icons/scissors.svg")))
        self.trim_start_button.setIconSize(QSize(24, 24))

        self.trim_end_button = QPushButton(" Trim End")
        self.trim_end_button.setIcon(QIcon(resource_path("icons/scissors.svg")))
        self.trim_end_button.setIconSize(QSize(24, 24))

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(self.load_button)
        controls_layout.addWidget(self.play_pause_button)
        controls_layout.addWidget(self.in_button)
        controls_layout.addWidget(self.out_button)
        controls_layout.addWidget(self.cut_button)
        controls_layout.addWidget(self.export_button)
        controls_layout.addWidget(self.trim_start_button)
        controls_layout.addWidget(self.trim_end_button)

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.video_widget)
        main_layout.addWidget(self.timeline_slider)
        main_layout.addWidget(self.timeline_label)
        main_layout.addLayout(controls_layout)
        self.setLayout(main_layout)

        # connections
        self.load_button.clicked.connect(self.load_video)
        self.play_pause_button.clicked.connect(self.toggle_play)
        self.timeline_slider.sliderMoved.connect(self.seek_position)
        self.media_player.positionChanged.connect(self.update_slider)
        self.media_player.durationChanged.connect(self.set_duration)
        self.media_player.playbackStateChanged.connect(self.on_playback_state_changed)
        self.media_player.mediaStatusChanged.connect(self.on_media_status_changed)

        self.in_button.clicked.connect(self.set_in)
        self.out_button.clicked.connect(self.set_out)
        self.cut_button.clicked.connect(self.cut_video)
        self.export_button.clicked.connect(self.export_cut)
        self.trim_start_button.clicked.connect(self.trim_start)
        self.trim_end_button.clicked.connect(self.trim_end)

        self.in_point = 0
        self.out_point = 0
        self.video_path = None
        self.cut_video_path = None
        self.duration = 0

    # --- player controls & UI updates ---

    def load_video(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Video", "", "Video Files (*.mp4 *.mkv *.avi)")
        if not file_path:
            return
        self.video_path = file_path
        self.media_player.setSource(QUrl.fromLocalFile(file_path))
        self.media_player.play()  # start immediately so you see video
        # button/icon will update via on_playback_state_changed

    def toggle_play(self):
        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_pause_button.setText(" Pause")
            self.play_pause_button.setIcon(QIcon(resource_path("icons/pause.svg")))
        else:
            self.play_pause_button.setText(" Play")
            self.play_pause_button.setIcon(QIcon(resource_path("icons/play.svg")))

    def on_media_status_changed(self, status):
        # Give friendlier hints if the media can't be loaded
        if status == QMediaPlayer.MediaStatus.InvalidMedia:
            QMessageBox.critical(self, "Cannot Load Video", "This file can't be played by Qt Multimedia.\nTry MP4 (H.264 + AAC).")

    def update_slider(self, position):
        self.timeline_slider.setValue(position)
        self.timeline_label.setText(f"{self.format_time(position)} / {self.format_time(self.duration)}")

    def set_duration(self, duration):
        self.duration = duration
        self.timeline_slider.setRange(0, duration)
        self.timeline_label.setText(f"00:00 / {self.format_time(duration)}")

    def seek_position(self, position):
        self.media_player.setPosition(position)

    def format_time(self, ms):
        seconds = ms // 1000
        minutes = seconds // 60
        seconds = seconds % 60
        return f"{minutes:02}:{seconds:02}"

    # --- edit actions ---

    def set_in(self):
        self.in_point = self.media_player.position()
        QMessageBox.information(self, "IN Point Set", f"IN point set at {self.in_point / 1000:.2f} seconds")

    def set_out(self):
        self.out_point = self.media_player.position()
        QMessageBox.information(self, "OUT Point Set", f"OUT point set at {self.out_point / 1000:.2f} seconds")

    def cut_video(self):
        if not self.video_path:
            QMessageBox.warning(self, "No Video", "Load a video first.")
            return

        if self.out_point > self.media_player.duration():
            QMessageBox.warning(self, "Invalid OUT", "OUT point exceeds video length.")
            return

        if self.in_point >= self.out_point:
            QMessageBox.warning(self, "Invalid Cut", "IN point must be before OUT point.")
            return

        cut_path, error = logic.cut_video_ffmpeg(self.video_path, self.in_point, self.out_point)
        if cut_path:
            self.cut_video_path = cut_path
            self.media_player.setSource(QUrl.fromLocalFile(cut_path))
            self.media_player.play()
            QMessageBox.information(self, "Cut Ready", "Video cut preview ready.")
        else:
            QMessageBox.critical(self, "Error", f"Cut failed:\n{error}")

    def export_cut(self):
        if not self.cut_video_path or not os.path.exists(self.cut_video_path):
            QMessageBox.warning(self, "No Cut", "Please cut the video first.")
            return

        output_path, _ = QFileDialog.getSaveFileName(self, "Save Exported Video", "", "MP4 Files (*.mp4)")
        if not output_path:
            return

        self.media_player.stop()
        self.media_player.setSource(QUrl())  # clear media

        success, error = logic.export_cut_video(self.cut_video_path, output_path)
        if success:
            QMessageBox.information(self, "Exported", f"Video saved to:\n{output_path}")
            self.cut_video_path = None
            if self.video_path:
                self.media_player.setSource(QUrl.fromLocalFile(self.video_path))
        else:
            QMessageBox.critical(self, "Export Error", error)

    def trim_start(self):
        if not self.video_path:
            QMessageBox.warning(self, "No Video", "Load a video first.")
            return

        trim_point = self.in_point / 1000  # convert ms to seconds
        if trim_point <= 0:
            QMessageBox.warning(self, "Invalid Trim", "IN point must be greater than zero.")
            return

        new_path, error = logic.trim_video_start(self.video_path, trim_point)
        if new_path:
            self.video_path = new_path
            self.media_player.setSource(QUrl.fromLocalFile(new_path))
            self.media_player.play()
            QMessageBox.information(self, "Trim Start", "Video trimmed from start successfully.")
            self.in_point = 0
            self.out_point = 0
        else:
            QMessageBox.critical(self, "Trim Error", error)

    def trim_end(self):
        if not self.video_path:
            QMessageBox.warning(self, "No Video", "Load a video first.")
            return

        trim_point = self.out_point / 1000  # convert ms to seconds
        duration = self.media_player.duration() / 1000
        if trim_point >= duration or trim_point <= 0:
            QMessageBox.warning(self, "Invalid Trim", "OUT point must be within video duration.")
            return

        new_path, error = logic.trim_video_end(self.video_path, trim_point)
        if new_path:
            self.video_path = new_path
            self.media_player.setSource(QUrl.fromLocalFile(new_path))
            self.media_player.play()
            QMessageBox.information(self, "Trim End", "Video trimmed from end successfully.")
            self.in_point = 0
            self.out_point = 0
        else:
            QMessageBox.critical(self, "Trim Error", error)

class TimelineWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.clips_video = []  # list of (start_sec, duration_sec, label)
        self.clips_audio = []
        self.duration = 60  # timeline duration in seconds, will update dynamically
        self.caption_segments = []

    def add_caption_segment(self, start, duration):
        segment = {'start': start, 'duration': duration}
        self.caption_segments.append(segment)
        self.update()

    def paintEvent(self, event):
        if self.duration <= 0:
            return  # Nothing to draw if duration invalid

        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(30, 30, 30))  # dark background

        width = self.width()
        height = self.height()

        # Draw time ruler on top (every 5 seconds)
        painter.setPen(QPen(QColor(180, 180, 180)))
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)

        # Convert duration to int to avoid TypeError in range()
        for t in range(0, int(self.duration) + 1, 5):
            x = (t / self.duration) * width
            painter.drawLine(int(x), 0, int(x), 15)
            painter.drawText(int(x) + 2, 12, f"{t}s")

        lane_height = (height - 20) / 2

        # Draw video lane background
        painter.fillRect(0, 20, width, lane_height, QColor(50, 50, 80))
        painter.setPen(QPen(QColor(100, 100, 160)))
        painter.drawText(5, 40, "Video Track")

        # Draw audio lane background
        painter.fillRect(0, 20 + lane_height, width, lane_height, QColor(50, 80, 50))
        painter.setPen(QPen(QColor(100, 160, 100)))
        painter.drawText(5, 20 + lane_height + 20, "Audio Track")

        # Draw video clips as rectangles
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(120, 120, 255))
        for start, duration, label in self.clips_video:
            x = (start / self.duration) * width
            w = (duration / self.duration) * width
            rect = QRect(int(x), 20 + 5, int(w), int(lane_height - 10))
            painter.drawRect(rect)
            painter.setPen(QColor(230, 230, 255))
            painter.drawText(rect.adjusted(5, 5, -5, -5), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, label)
            painter.setPen(Qt.PenStyle.NoPen)

        # Draw audio clips as rectangles
        painter.setBrush(QColor(120, 255, 120))
        for start, duration, label in self.clips_audio:
            x = (start / self.duration) * width
            w = (duration / self.duration) * width
            rect = QRect(int(x), 20 + lane_height + 5, int(w), int(lane_height - 10))
            painter.drawRect(rect)
            painter.setPen(QColor(230, 255, 230))
            painter.drawText(rect.adjusted(5, 5, -5, -5), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, label)
            painter.setPen(Qt.PenStyle.NoPen)
        
        painter.setPen(QPen(QColor(255, 255, 255)))
        painter.setBrush(QColor(200, 100, 100))

        box_height = 20
        box_width = 20
        y_pos = self.height() - box_height - 5

        for i, seg in enumerate(self.caption_segments):
            start = seg['start']
            width = self.width()
            duration = self.duration if self.duration > 0 else 1  # avoid div by zero
            x = int((start / duration) * width)
            rect = QRect(x, y_pos, box_width, box_height)
            painter.drawRect(rect)
            painter.setPen(QColor(255, 255, 255))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(i + 1))
            painter.setPen(QPen(QColor(200, 100, 100)))

    def set_duration(self, duration):
        self.duration = duration
        self.update()

    def add_video_clip(self, start, duration, label):
        self.clips_video.append((start, duration, label))
        self.update()

    def add_audio_clip(self, start, duration, label):
        self.clips_audio.append((start, duration, label))
        self.update()

    def clear_clips(self):
        self.clips_video.clear()
        self.clips_audio.clear()
        self.update()

    def mousePressEvent(self, event):
        box_height = 20
        box_width = 20
        y_pos = self.height() - box_height - 5
        x_click = event.position().x()  # For PyQt6, otherwise event.x() for PyQt5
        y_click = event.position().y()

        for i, seg in enumerate(self.caption_segments):
            start = seg['start']
            width = self.width()
            duration = self.duration if self.duration > 0 else 1
            x = int((start / duration) * width)
            rect = QRect(x, y_pos, box_width, box_height)

            if rect.contains(int(x_click), int(y_click)):
                self.open_view_popup(i)
                break

    def open_view_popup(self, index):
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel

        seg = self.caption_segments[index]

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Caption Segment {index + 1} Times")

        layout = QVBoxLayout(dialog)

        start = seg.get('start', 0)
        duration = seg.get('duration', 0)
        end = start + duration

        layout.addWidget(QLabel(f"Start time: {start:.3f} seconds"))
        layout.addWidget(QLabel(f"End time: {end:.3f} seconds"))

        dialog.exec()

class AutomationTab(QWidget):
    def __init__(self):
        super().__init__()

        self.video_player = QMediaPlayer()
        self.video_widget = VideoWithOverlay()
        self.video_player = self.video_widget.player
        self.video_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # Audio player + output
        self.audio_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.audio_player.setAudioOutput(self.audio_output)

        # Timeline widget (your custom widget)
        self.timeline = TimelineWidget()

        # Control buttons
        self.play_button = QPushButton("Play")
        self.load_video_btn = QPushButton("Load Video")
        self.load_audio_btn = QPushButton("Load Audio")
        self.transcribe_btn = QPushButton("Transcribe Audio")

        # Slider for position
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 1000)

        # Text edit for transcription output
        self.transcription_output = QTextEdit()
        self.transcription_output.setReadOnly(False)
        self.transcription_output.setEnabled(True)
        self.transcription_output.setFocusPolicy(Qt.StrongFocus)
        self.transcription_output.setPlaceholderText("Transcription output will appear here...")
        self.transcription_output.textChanged.connect(self.update_caption_from_text)

        # Layout setup
        layout = QVBoxLayout()
        layout.addWidget(self.video_widget, 3)  # video preview with captions painted
        layout.addWidget(self.timeline, 1)

        controls_layout = QHBoxLayout()
        controls_layout.addWidget(self.play_button)
        self.time_label = QLabel("00:00:00")
        self.time_label.setStyleSheet("color: white; font-weight: bold;")
        controls_layout.addWidget(self.time_label)
        controls_layout.addWidget(self.slider)
        controls_layout.addWidget(self.load_video_btn)
        controls_layout.addWidget(self.load_audio_btn)
        controls_layout.addWidget(self.transcribe_btn)

        layout.addLayout(controls_layout)
        layout.addWidget(self.transcription_output, 1)
        self.setLayout(layout)

        # Debug size and visibility
        print("Video widget size:", self.video_widget.size())
        print("Video widget visible:", self.video_widget.isVisible())

        # Connect signals
        self.play_button.clicked.connect(self.toggle_playback)
        self.load_video_btn.clicked.connect(self.import_video)
        self.load_audio_btn.clicked.connect(self.import_audio)
        self.transcribe_btn.clicked.connect(self.transcribe_audio)
        self.slider.sliderMoved.connect(self.set_position)

        self.video_player.positionChanged.connect(self.position_changed)
        self.video_player.durationChanged.connect(self.duration_changed)
        self.video_player.mediaStatusChanged.connect(self.handle_media_status)

        self.audio_player.durationChanged.connect(self.audio_duration_changed)

        self.duration_ms = 0
        self.current_audio_path = None

        self.font_size_combo = QComboBox()
        font_sizes = [8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 36, 40]
        for size in font_sizes:
            self.font_size_combo.addItem(str(size))

        self.font_size_combo.setCurrentText("24")  # default font size
        self.font_size_combo.currentTextChanged.connect(self.update_caption_font_size)

        # Add it to your layout (replace 'controls_layout' with your actual layout)
        controls_layout.addWidget(QLabel("Caption Font Size:"))
        controls_layout.addWidget(self.font_size_combo)

        self.custom_caption_segments = []

        self.add_caption_btn = QPushButton("Add Caption Segment")
        controls_layout.addWidget(self.add_caption_btn)
        self.add_caption_btn.clicked.connect(self.add_caption_segment)

        self.export_btn = QPushButton("Export Video with Captions")
        controls_layout.addWidget(self.export_btn)
        self.export_btn.clicked.connect(self.export_video_with_captions)
        
    def format_time(self, seconds):
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        millis = int((seconds - int(seconds)) * 100)
        return f"{minutes:02}:{secs:02}:{millis:02}"


    def update_caption_font_size(self, size_str):
        try:
            size = int(size_str)
            font = self.video_widget.caption_item.font()
            font.setPointSize(size)
            self.video_widget.caption_item.setFont(font)
            self.video_widget.update()  # repaint with new font size
        except ValueError:
            pass

    def import_video(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Import Video", "", "Video Files (*.mp4 *.avi *.mkv *.mov)")
        if file_path:
            self.video_player.setSource(QUrl.fromLocalFile(file_path))
            self.video_player.pause()
            self.play_button.setText("Play")
            self.timeline.clear_clips()  # updated
            self.video_widget.set_caption("")  # clear captions on video
            self.video_widget.raise_()

    def import_audio(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Import Audio", "", "Audio Files (*.mp3 *.wav *.aac)")
        if file_path:
            self.audio_player.setSource(QUrl.fromLocalFile(file_path))
            self.audio_player.pause()
            self.play_button.setText("Play")
            self.timeline.clear_clips()  # updated
            self.current_audio_path = file_path
            self.video_widget.set_caption("")
            self.video_widget.raise_()

            print("Video widget size after loading video:", self.video_widget.size())
            print("Video widget visible after loading video:", self.video_widget.isVisible())

    def update_caption_from_text(self):
        # Whenever transcription text changes, update caption overlay on video
        text = self.transcription_output.toPlainText()
        self.video_widget.set_caption(text)
        self.video_widget.raise_()

    def audio_duration_changed(self, duration):
        if duration > 0:
            self.timeline.add_audio_clip(0, duration / 1000, "Audio Clip")  # updated

    def toggle_playback(self):
        if self.video_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.video_player.pause()
            self.audio_player.pause()
            self.play_button.setText("Play")
        else:
            self.video_player.play()
            self.audio_player.play()
            self.play_button.setText("Pause")

    def position_changed(self, position):
        if self.duration_ms > 0:
            # Update slider position
            self.slider.blockSignals(True)
            self.slider.setValue(int(position / self.duration_ms * 1000))
            self.slider.blockSignals(False)

        # ---- Caption segment logic ----
        current_sec = position / 1000.0  # Convert ms to seconds
        self.time_label.setText(self.format_time(current_sec))
        caption = ""

        for segment in self.custom_caption_segments:
            if segment["start"] <= current_sec <= segment["end"]:
                caption = segment["text"]
                break

        self.video_widget.set_caption(caption)

    def duration_changed(self, duration):
        self.duration_ms = duration
        self.timeline.set_duration(duration / 1000)  # updated
        self.timeline.clear_clips()  # updated
        self.timeline.add_video_clip(0, duration / 1000, "Video Clip")  # updated

    def set_position(self, pos):
        if self.duration_ms > 0:
            new_pos = int(pos / 1000 * self.duration_ms)
            self.video_player.setPosition(new_pos)
            self.audio_player.setPosition(new_pos)
            self.time_label.setText(self.format_time(new_pos / 1000.0))

    def handle_media_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.video_player.stop()
            self.audio_player.stop()
            self.play_button.setText("Play")

    def transcribe_audio(self):
        if not self.current_audio_path:
            QMessageBox.warning(self, "No Audio Loaded", "Please load an audio file before transcribing.")
            return

        self.transcribe_btn.setEnabled(False)
        self.transcription_output.setPlainText("Transcribing... Please wait.")
        self.video_widget.set_caption("")
        self.video_widget.raise_()

        try:
            segments, error = logic.transcribe_audio(self.current_audio_path)

            if error:
                QMessageBox.critical(self, "Transcription Error", error)
                self.transcription_output.setPlainText("")
            else:
                captions_text = ""
                full_caption = ""
                for seg in segments:
                    start = seg.get("start", 0)
                    end = seg.get("end", 0)
                    text = seg.get("text", "").strip()
                    captions_text += f"[{start:.1f}s - {end:.1f}s] {text}\n"
                    full_caption += text + " "


                self.transcription_output.setPlainText(captions_text)

                self.video_widget.set_caption(full_caption.strip())


                self.video_widget.set_caption(full_caption.strip())
                self.video_widget.raise_()

        except Exception as e:
            self.transcription_output.setPlainText(f"Exception: {str(e)}")

        finally:
            self.transcribe_btn.setEnabled(True)
    
    def add_caption_segment(self):
        cursor = self.transcription_output.textCursor()
        selected_text = cursor.selectedText().strip()
        if not selected_text:
            QMessageBox.warning(self, "No Selection", "Select text first")
            return

        current_sec = self.video_player.position() / 1000.0
        default_start = current_sec
        default_end = current_sec + 2.0

        dialog = CaptionTimingDialog(default_start, default_end, self)
        if dialog.exec() == QDialog.Accepted:
            start_str, end_str = dialog.get_times()
            start_sec = self.parse_time_str(start_str)
            end_sec = self.parse_time_str(end_str)

            if start_sec is None or end_sec is None:
                return
            if end_sec <= start_sec:
                QMessageBox.warning(self, "Invalid Time Range", "End time must be greater than start time.")
                return

            segment = {"start": start_sec, "end": end_sec, "text": selected_text}
            self.custom_caption_segments.append(segment)
            self.timeline.add_caption_segment(start_sec, end_sec - start_sec)

            # Update caption overlay immediately with selected text
            self.video_widget.set_caption(selected_text)
            self.video_widget.raise_()


    def parse_time_str(self, time_str):
        try:
            parts = time_str.split(':')
            if len(parts) != 3:
                raise ValueError("Time format must be mm:ss:ms")
            mm = int(parts[0])
            ss = int(parts[1])
            ms = int(parts[2])
            if not (0 <= ss < 60) or not (0 <= ms < 100):
                raise ValueError("Seconds must be 0-59 and milliseconds 0-99")
            total_seconds = mm * 60 + ss + ms / 100.0
            return total_seconds
        except Exception as e:
            QMessageBox.warning(self, "Invalid Time Format", f"Time must be in mm:ss:ms format.\nError: {e}")
            return None

    def export_video_with_captions(self):
        if not self.video_player.source().isLocalFile():
            QMessageBox.warning(self, "No Video Loaded", "Please load a video file before exporting.")
            return

        if not self.custom_caption_segments:
            QMessageBox.warning(self, "No Captions", "No caption segments to export.")
            return

        # Ask user where to save output video
        output_path, _ = QFileDialog.getSaveFileName(self, "Save Video with Burned Captions", "", "MP4 Video (*.mp4)")
        if not output_path:
            return

        # Prepare temporary SRT file from caption segments
        srt_path = "temp_subtitles.srt"
        try:
            with open(srt_path, "w", encoding="utf-8") as f:
                for i, seg in enumerate(self.custom_caption_segments, start=1):
                    start_srt = self.format_time_srt(seg["start"])
                    end_srt = self.format_time_srt(seg["end"])
                    text = seg["text"]
                    f.write(f"{i}\n{start_srt} --> {end_srt}\n{text}\n\n")

            # Call logic function to burn subtitles
            success, msg = logic.burn_subtitles_into_video(self.video_player.source().toLocalFile(), srt_path, output_path)

            if success:
                QMessageBox.information(self, "Export Success", f"Video saved to:\n{output_path}")
            else:
                QMessageBox.critical(self, "Export Failed", f"Error:\n{msg}")

        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def format_time_srt(self, seconds):
        ms = int((seconds - int(seconds)) * 1000)
        s = int(seconds) % 60
        m = (int(seconds) // 60) % 60
        h = int(seconds) // 3600
        return f"{h:02}:{m:02}:{s:02},{ms:03}"


class VideoWithOverlay(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        scene = QGraphicsScene(self)
        self.setScene(scene)

        self.video_item = QGraphicsVideoItem()
        scene.addItem(self.video_item)

        # Create caption overlay as text item
        self.caption_item = DraggableCaptionItem("")
        font = QFont("Arial", 24, QFont.Bold)
        self.caption_item.setFont(font)
        self.caption_item.setDefaultTextColor(QColor("white"))
        scene.addItem(self.caption_item)

        # Media player setup
        self.player = QMediaPlayer(self)
        self.player.setVideoOutput(self.video_item)

    def set_caption(self, text):
        self.caption_item.setHtml(f"""
            <div style="padding: 8px; border-radius: 6px;">
                {text}
            </div>
        """)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self.video_item, Qt.KeepAspectRatio)

        # Keep caption at bottom center
        video_rect = self.video_item.boundingRect()
        caption_rect = self.caption_item.boundingRect()
        caption_pos_x = video_rect.width() / 2 - caption_rect.width() / 2
        caption_pos_y = video_rect.height() - caption_rect.height() - 20  # 20 px margin from bottom
        self.caption_item.setPos(caption_pos_x, caption_pos_y)

class DraggableCaptionItem(QGraphicsTextItem):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setFlags(
            QGraphicsItem.ItemIsSelectable |
            QGraphicsItem.ItemIsMovable
        )
        self.setAcceptHoverEvents(True)
        self._drag_active = False

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_active = True
            self._drag_start_pos = event.pos()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_active:
            delta = event.pos() - self._drag_start_pos
            self.moveBy(delta.x(), delta.y())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_active = False
            event.accept()
        else:
            super().mouseReleaseEvent(event)

class CaptionTimingDialog(QDialog):
    def __init__(self, default_start, default_end, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Set Caption Timing")

        layout = QVBoxLayout()

        # Start time input
        start_layout = QHBoxLayout()
        start_layout.addWidget(QLabel("Start Time (mm:ss:ms):"))
        self.start_input = QLineEdit(self.seconds_to_str(default_start))
        start_layout.addWidget(self.start_input)
        layout.addLayout(start_layout)

        # End time input
        end_layout = QHBoxLayout()
        end_layout.addWidget(QLabel("End Time (mm:ss:ms):"))
        self.end_input = QLineEdit(self.seconds_to_str(default_end))
        end_layout.addWidget(self.end_input)
        layout.addLayout(end_layout)

        # Buttons
        buttons_layout = QHBoxLayout()
        ok_btn = QPushButton("OK")
        cancel_btn = QPushButton("Cancel")
        buttons_layout.addWidget(ok_btn)
        buttons_layout.addWidget(cancel_btn)
        layout.addLayout(buttons_layout)

        ok_btn.clicked.connect(self.accept)
        cancel_btn.clicked.connect(self.reject)

        self.setLayout(layout)

    def seconds_to_str(self, seconds):
        mm = int(seconds // 60)
        ss = int(seconds % 60)
        ms = int(round((seconds - int(seconds)) * 100))
        return f"{mm:02d}:{ss:02d}:{ms:02d}"

    def get_times(self):
        return self.start_input.text().strip(), self.end_input.text().strip()

class SegmentManagerWidget(QWidget):
    def __init__(self):
        super().__init__()

        self.segments = []  # This will store your segment data (list of dicts or strings)

        # Layout
        self.layout = QVBoxLayout(self)

        # Input area to add new segment (for example, a QLineEdit)
        input_layout = QHBoxLayout()
        self.segmentInput = QLineEdit()
        self.addSegmentButton = QPushButton("Add Segment")
        input_layout.addWidget(QLabel("New Segment:"))
        input_layout.addWidget(self.segmentInput)
        input_layout.addWidget(self.addSegmentButton)
        self.layout.addLayout(input_layout)

        # List widget to display segments
        self.segmentListWidget = QListWidget()
        self.layout.addWidget(self.segmentListWidget)

        # Delete button
        self.deleteSegmentButton = QPushButton("Delete Selected Segment")
        self.layout.addWidget(self.deleteSegmentButton)

        # Connect buttons
        self.addSegmentButton.clicked.connect(self.add_segment)
        self.deleteSegmentButton.clicked.connect(self.delete_selected_segment)

    def add_segment(self):
        text = self.segmentInput.text().strip()
        if not text:
            QMessageBox.warning(self, "Input Error", "Please enter a segment description.")
            return

        # Add to list widget
        self.segmentListWidget.addItem(text)

        # Store in segments list
        self.segments.append(text)

        # Clear input
        self.segmentInput.clear()

    def delete_selected_segment(self):
        selected_items = self.segmentListWidget.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No selection", "Please select a segment to delete.")
            return

        for item in selected_items:
            row = self.segmentListWidget.row(item)
            self.segmentListWidget.takeItem(row)
            del self.segments[row]

class AutoBulkTab(QWidget):
    def __init__(self):
        super().__init__()

        self.video_path = None
        self.output_folder = None
        self.cut_duration = 60  # default seconds

        layout = QVBoxLayout()

        # Load video button
        self.loadVideoBtn = QPushButton("Load Video")
        self.loadVideoBtn.clicked.connect(self.load_video)
        layout.addWidget(self.loadVideoBtn)

        # Show selected video
        self.videoLabel = QLabel("No video loaded")
        layout.addWidget(self.videoLabel)

        # Select output folder
        self.selectOutputBtn = QPushButton("Select Output Folder")
        self.selectOutputBtn.clicked.connect(self.select_output_folder)
        layout.addWidget(self.selectOutputBtn)

        self.outputFolderLabel = QLabel("No output folder selected")
        layout.addWidget(self.outputFolderLabel)

        # Cut duration input
        duration_layout = QHBoxLayout()
        duration_layout.addWidget(QLabel("Cut Duration (seconds):"))
        self.durationInput = QLineEdit(str(self.cut_duration))
        duration_layout.addWidget(self.durationInput)
        layout.addLayout(duration_layout)

        # Start button
        self.startBtn = QPushButton("Start Cutting")
        self.startBtn.clicked.connect(self.start_cutting)
        layout.addWidget(self.startBtn)

        # Status box
        self.statusBox = QTextEdit()
        self.statusBox.setReadOnly(True)
        layout.addWidget(self.statusBox)

        self.setLayout(layout)

    def load_video(self):
        file_dialog = QFileDialog()
        video_file, _ = file_dialog.getOpenFileName(self, "Select Video File", "", "Video Files (*.mp4 *.mkv *.avi *.mov)")
        if video_file:
            self.video_path = video_file
            self.videoLabel.setText(f"Loaded video: {os.path.basename(video_file)}")
            self.log(f"Video loaded: {video_file}")

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.output_folder = folder
            self.outputFolderLabel.setText(f"Output folder: {folder}")
            self.log(f"Output folder selected: {folder}")

    def start_cutting(self):
        if not self.video_path:
            QMessageBox.warning(self, "No video", "Please load a video first.")
            return
        if not self.output_folder:
            QMessageBox.warning(self, "No output folder", "Please select an output folder.")
            return

        try:
            duration = int(self.durationInput.text())
            if duration <= 0:
                raise ValueError
            self.cut_duration = duration
        except ValueError:
            QMessageBox.warning(self, "Invalid duration", "Please enter a valid positive integer for cut duration.")
            return

        self.startBtn.setEnabled(False)
        self.log("Starting cutting process...")

        # Start a thread to avoid UI freezing
        self.worker = CuttingWorker(self.video_path, self.output_folder, self.cut_duration)
        self.worker.progress.connect(self.log)
        self.worker.finished.connect(self.cutting_finished)
        self.worker.start()

    def log(self, message):
        self.statusBox.append(message)

    def cutting_finished(self):
        self.log("Cutting finished!")
        self.startBtn.setEnabled(True)


class CuttingWorker(QThread):
    progress = Signal(str)
    finished = Signal()

    def __init__(self, video_path, output_folder, cut_duration):
        super().__init__()
        self.video_path = video_path
        self.output_folder = output_folder
        self.cut_duration = cut_duration

    def run(self):
        # Get video duration using ffprobe (via ffmpeg)
        duration = self.get_video_duration(self.video_path)
        if duration is None:
            self.progress.emit("Failed to get video duration.")
            self.finished.emit()
            return

        self.progress.emit(f"Video duration: {duration:.2f} seconds")

        num_cuts = math.ceil(duration / self.cut_duration)
        self.progress.emit(f"Number of segments to cut: {num_cuts}")

        for i in range(num_cuts):
            start = i * self.cut_duration
            end = min((i + 1) * self.cut_duration, duration)
            self.progress.emit(f"Cutting segment {i+1}: {start:.2f}s to {end:.2f}s")

            temp_path, err = logic.cut_video_ffmpeg(self.video_path, int(start * 1000), int(end * 1000))
            if not temp_path:
                self.progress.emit(f"Error cutting segment {i+1}: {err}")
                continue

            output_path = os.path.join(self.output_folder, f"{i+1}.mp4")
            success, err = logic.export_cut_video(temp_path, output_path)
            if success:
                self.progress.emit(f"Segment {i+1} exported to {output_path}")
            else:
                self.progress.emit(f"Failed to export segment {i+1}: {err}")

        self.finished.emit()

    def get_video_duration(self, video_path):
        import subprocess
        try:
            cmd = [
                logic.FFMPEG_PATH,
                '-i', video_path,
                '-hide_banner',
                '-v', 'error',
                '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1'
            ]
            # Note: ffprobe is usually separate tool, but if not available,
            # fallback to ffmpeg with error level
            # For simplicity, call ffprobe from ffmpeg here
            result = subprocess.run(
                ['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                 '-of', 'default=noprint_wrappers=1:nokey=1', video_path],
                capture_output=True,
                text=True
            )
            duration_str = result.stdout.strip()
            return float(duration_str)
        except Exception as e:
            self.progress.emit(f"Error getting duration: {str(e)}")
            return None