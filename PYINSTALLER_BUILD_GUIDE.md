# PyInstaller Build Guide for Windows Distribution

## Entry Point
**main.py** is the correct entry point for this application.

## Code Modifications Made

### 1. gui.py - Added Resource Path Function
- Added `import sys` at the top
- Added `resource_path()` function to handle bundled files
- Updated all `QIcon()` calls to use `resource_path()` for icon files
- Icons affected: download.svg, folder.svg, play.svg, pause.svg, video.svg, music.svg, scissors.svg

### 2. logic.py - Already Has Resource Path Function
The `resource_path()` function is already implemented and correctly used for `ffmpeg.exe`

## Required PyInstaller Build Command

```cmd
pyinstaller --noconsole --onedir --name "YouTubeDownloader" ^
    --add-data "ffmpeg.exe;." ^
    --add-data "icons;icons" ^
    --hidden-import "PySide6.QtCore" ^
    --hidden-import "PySide6.QtGui" ^
    --hidden-import "PySide6.QtWidgets" ^
    --hidden-import "PySide6.QtMultimedia" ^
    --hidden-import "PySide6.QtMultimediaWidgets" ^
    --collect-binaries "PySide6" ^
    --collect-data "PySide6" ^
    main.py
```

### Build Command Explanation:
- `--noconsole`: Hides the console window (GUI application)
- `--onedir`: Creates a folder-based distribution (not single EXE)
- `--name "YouTubeDownloader"`: Sets the application name
- `--add-data "ffmpeg.exe;."`: Bundles ffmpeg.exe in the root directory
- `--add-data "icons;icons"`: Bundles the icons folder
- `--hidden-import`: Ensures PySide6 multimedia modules are included
- `--collect-binaries` and `--collect-data`: Collects all PySide6 dependencies

## Windows Runtime Dependencies

The following files will be included in the build folder and must be present for the app to run:

### Required Dependencies (bundled automatically by PyInstaller):
1. **Visual C++ Redistributable** - Usually already installed on Windows machines
   - If users get "MSVCP140.dll missing" errors, they need to install:
   - Microsoft Visual C++ Redistributable for Visual Studio 2015-2022
   - Download from: https://aka.ms/vs/17/release/vc_redist.x64.exe

2. **PySide6 Libraries** - Bundled automatically by PyInstaller
   - Qt libraries (Qt6Core.dll, Qt6Gui.dll, Qt6Widgets.dll, Qt6Multimedia.dll)
   - Platform plugins (qwindows.dll)
   - Image format plugins
   - Multimedia plugins

3. **Python Runtime** - Bundled automatically by PyInstaller
   - Python3x.dll
   - Standard library modules

### External Dependencies (manually added):
1. **ffmpeg.exe** - Added via `--add-data`
   - Required for video/audio conversion and cutting
   - Must be in the same directory as the executable

2. **Icons folder** - Added via `--add-data`
   - Contains SVG icons for the UI

## Distribution Folder Structure

After building, the output folder will look like:

```
dist/YouTubeDownloader/
├── YouTubeDownloader.exe  (Main executable)
├── ffmpeg.exe              (FFmpeg binary)
├── icons/                  (Icons folder)
│   ├── download.svg
│   ├── folder.svg
│   ├── music.svg
│   ├── pause.svg
│   ├── play.svg
│   ├── scissors.svg
│   └── video.svg
├── PySide6/                (Qt libraries)
├── _internal/              (Python runtime and dependencies)
│   ├── python3x.dll
│   └── ...
└── (other DLL files)
```

## Testing Before Distribution

1. **Build the application:**
   ```cmd
   pyinstaller --noconsole --onedir --name "YouTubeDownloader" ^
       --add-data "ffmpeg.exe;." ^
       --add-data "icons;icons" ^
       --hidden-import "PySide6.QtCore" ^
       --hidden-import "PySide6.QtGui" ^
       --hidden-import "PySide6.QtWidgets" ^
       --hidden-import "PySide6.QtMultimedia" ^
       --hidden-import "PySide6.QtMultimediaWidgets" ^
       --collect-binaries "PySide6" ^
       --collect-data "PySide6" ^
       main.py
   ```

2. **Test the built app:**
   - Navigate to `dist/YouTubeDownloader/`
   - Double-click `YouTubeDownloader.exe`
   - Test all features:
     - Download tab: Try downloading a video
     - Edit tab: Load and cut a video
     - Automation tab: Test transcription
     - Auto Bulk tab: Test bulk cutting
   - Verify icons display correctly
   - Check that no console window appears

3. **Test on a clean machine:**
   - Copy the entire `dist/YouTubeDownloader/` folder to a Windows machine without Python
   - Run the executable
   - Verify all features work

## Known Issues and Solutions

### Issue: "ffprobe not found" error
**Solution:** The user's system needs ffprobe in PATH, OR you should include ffprobe.exe with ffmpeg.exe. Add this to build:
```cmd
--add-data "ffprobe.exe;."
```

### Issue: Whisper model fails to load
**Solution:** The Whisper "base" model will be downloaded on first run (~140MB). It's cached in:
```
C:\Users\<username>\.cache\whisper\
```
If you want to bundle the model, add:
```cmd
--add-data "C:\Users\<username>\.cache\whisper\base.pt;.cache\whisper"
```
And update logic.py to look in the bundled location.

### Issue: Application won't start
**Solution:**
1. Check if Visual C++ Redistributable is installed
2. Run from command line to see error messages (remove `--noconsole` temporarily)
3. Ensure all files in the build folder are present

### Issue: Icons not displaying
**Solution:**
1. Verify icons folder is in the same directory as the EXE
2. Check that `resource_path()` function is working correctly
3. Add `--debug all` to PyInstaller command to see what's being bundled

## Alternative: Creating a Single-File Distribution

If you prefer a single EXE (not recommended for this app due to size), use:

```cmd
pyinstaller --noconsole --onefile --name "YouTubeDownloader" ^
    --add-data "ffmpeg.exe;." ^
    --add-data "icons;icons" ^
    --hidden-import "PySide6.QtCore" ^
    --hidden-import "PySide6.QtGui" ^
    --hidden-import "PySide6.QtWidgets" ^
    --hidden-import "PySide6.QtMultimedia" ^
    --hidden-import "PySide6.QtMultimediaWidgets" ^
    --collect-binaries "PySide6" ^
    --collect-data "PySide6" ^
    main.py
```

Note: Single-file mode extracts to a temp directory on each run, which can cause issues with file paths.

## Building on Windows

Ensure you have the required packages installed:

```cmd
pip install pyinstaller pyinstaller-hooks-contrib
```

Then run the build command from your project directory.

## Final Notes

- The build folder can be compressed (ZIP/7z) for distribution
- Total size will be approximately 150-200 MB
- First run may be slower as Whisper downloads its model
- No Python installation is required on the target machine