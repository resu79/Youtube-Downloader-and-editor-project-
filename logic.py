import subprocess
import os
import shutil
import tempfile
import uuid
import sys  # Needed for resource_path

# Whisper imports
import whisper

def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.abspath(relative_path)

FFMPEG_PATH = resource_path("ffmpeg.exe")

def log_error(error_msg):
    with open("error_log.txt", "a") as f:
        f.write(error_msg + "\n")

def convert_to_h264_aac(input_path, output_path, threads=10):
    """Convert a video to H.264 video codec and AAC audio codec."""
    ffmpeg_cmd = [
        FFMPEG_PATH, "-y",
        "-i", input_path,
        "-c:v", "libx264",
        "-preset", "medium",
        "-c:a", "aac",
        "-b:a", "192k",
    ]
    if threads > 0:
        ffmpeg_cmd += ["-threads", str(threads)]
    ffmpeg_cmd.append(output_path)

    try:
        subprocess.run(ffmpeg_cmd, capture_output=True, check=True)
        return True, ""
    except subprocess.CalledProcessError as e:
        return False, e.stderr.decode()

def convert_to_mp3(input_path, output_path, threads=0):
    """Convert best audio to MP3."""
    ffmpeg_cmd = [
        FFMPEG_PATH, "-y",
        "-i", input_path,
        "-vn",
        "-c:a", "libmp3lame",
        "-b:a", "320k",
    ]
    if threads > 0:
        ffmpeg_cmd += ["-threads", str(threads)]
    ffmpeg_cmd.append(output_path)

    try:
        subprocess.run(ffmpeg_cmd, capture_output=True, check=True)
        return True, ""
    except subprocess.CalledProcessError as e:
        return False, e.stderr.decode()

def cut_video_ffmpeg(input_path, in_point_ms, out_point_ms):
    """Cut a video using ffmpeg and return the path to the temporary cut file."""
    start_sec = in_point_ms / 1000
    duration_sec = (out_point_ms - in_point_ms) / 1000

    temp_dir = tempfile.gettempdir()
    output_path = os.path.join(temp_dir, f"cut_preview_{uuid.uuid4().hex[:8]}.mp4")

    ffmpeg_cmd = [
        FFMPEG_PATH, "-y",
        "-i", input_path,
        "-ss", str(start_sec),
        "-t", str(duration_sec),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        output_path
    ]

    try:
        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return output_path, ""
    except subprocess.CalledProcessError as e:
        return None, e.stderr.decode()

def export_cut_video(temp_cut_path, output_path):
    """Move the temporary cut video to the chosen output path."""
    try:
        shutil.move(temp_cut_path, output_path)
        return True, ""
    except Exception as e:
        return False, str(e)

def trim_video_start(input_path, start_time_sec):
    """Trim video from the start (cut away everything before start_time_sec)."""
    base, ext = os.path.splitext(input_path)
    output_path = base + "_trimmed_start" + ext

    ffmpeg_cmd = [
        FFMPEG_PATH, "-y",
        "-i", input_path,
        "-ss", str(start_time_sec),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        output_path
    ]

    try:
        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return output_path, ""
    except subprocess.CalledProcessError as e:
        return None, e.stderr.decode()

def trim_video_end(input_path, end_time_sec):
    """Trim video from the end (cut away everything after end_time_sec)."""
    base, ext = os.path.splitext(input_path)
    output_path = base + "_trimmed_end" + ext

    ffmpeg_cmd = [
        FFMPEG_PATH, "-y",
        "-i", input_path,
        "-to", str(end_time_sec),
        "-c:v", "libx264",
        "-c:a", "aac",
        "-preset", "fast",
        output_path
    ]

    try:
        subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return output_path, ""
    except subprocess.CalledProcessError as e:
        return None, e.stderr.decode()

# ----------- Whisper transcription integration ------------

try:
    # Load the model once at module import
    whisper_model = whisper.load_model("base")
except Exception as e:
    whisper_model = None
    log_error(f"Failed to load Whisper model: {str(e)}")

def transcribe_audio(audio_path):
    """
    Transcribe an audio file using Whisper model, returning segments with timestamps.

    Returns:
        segments (list): List of dicts with 'start', 'end', 'text' keys.
        error (str): Empty if success, error message if failure.
    """
    if whisper_model is None:
        log_error("Whisper model not loaded.")
        return None, "Whisper model not loaded."

    try:
        result = whisper_model.transcribe(audio_path)
        segments = result.get("segments", [])
        return segments, ""
    except Exception as e:
        log_error(f"Whisper transcription error: {str(e)}")
        return None, str(e)

def burn_subtitles_into_video(input_video_path, srt_path, output_video_path):
    command = [
        FFMPEG_PATH,
        '-i', input_video_path,
        '-vf', f"subtitles={srt_path}",
        '-c:a', 'copy',
        output_video_path
    ]

    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    if result.returncode != 0:
        return False, result.stderr
    return True, "Success"