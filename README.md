# PyQt App

A standard library management application built with PyQt5.

## Features

- Import Excel files as libraries
- View and manage standard libraries
- Download libraries to local system
- Persistent data storage between sessions
- **PDF Report Generation**: Generate reports in DOCX and PDF formats with intelligent conversion methods

## Development Setup

1. Make sure you have Python 3.6+ installed
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python run.py
   ```

## PDF Conversion Requirements

The application supports generating PDF reports from DOCX files with intelligent conversion methods based on your operating system:

### Windows
- **Primary**: Microsoft Office (Word) - Best format preservation
- **Fallback**: LibreOffice
- **Last resort**: pypandoc

### macOS/Linux
- **Primary**: LibreOffice - Best format preservation
- **Fallback**: pypandoc

### Installation Guide

#### For Windows Users
1. **Microsoft Office** (Recommended): Install Microsoft Office/Word for best results
2. **LibreOffice** (Alternative): Download from [LibreOffice.org](https://www.libreoffice.org/)

#### For macOS Users
1. **LibreOffice** (Recommended): Install via Homebrew or download from [LibreOffice.org](https://www.libreoffice.org/)
   ```bash
   brew install --cask libreoffice
   ```
2. **pypandoc** (Fallback): Requires LaTeX engine installation

#### For Linux Users
1. **LibreOffice** (Recommended): Install via package manager
   ```bash
   # Ubuntu/Debian
   sudo apt-get install libreoffice
   
   # CentOS/RHEL
   sudo yum install libreoffice
   ```
2. **pypandoc** (Fallback): Install pandoc and LaTeX
   ```bash
   sudo apt-get install pandoc texlive
   ```

### Testing PDF Conversion
Run the test script to check available conversion methods:
```bash
python test_os_specific_conversion.py
```

## Building the Application

This application can be packaged as a standalone app using PyInstaller.

### Automatic Build

The easiest way to build the application is to use the included build script:

```bash
# Clean and build with current PyInstaller
python build.py --clean

# If you want to update PyInstaller before building
python build.py --clean --update-pyinstaller
```

### Manual Build

If you prefer to build manually:

windows首先安装GTK环境：https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases


1. Make sure PyInstaller is installed:
   ```bash
   pip install pyinstaller
   ```

2. Run PyInstaller with the spec file:
   ```bash
   pyinstaller pyqt-app.spec
   ```
3. Build Exe:
   ```bash
   pyinstaller run.spec --clean
   -w控制是否隐藏日志
   ```
## Data Storage

When running the application normally, data is stored in:
- macOS: `~/.pyqt-app/`
- Windows: `C:\Users\<username>\.pyqt-app\`
- Linux: `~/.pyqt-app/`

This location ensures data persistence between application launches and updates.

## Troubleshooting

### Data Loss After Closing Application

If you're experiencing data loss after closing the application:

1. Check if you're using the latest version of the application
2. Verify that the `~/.pyqt-app/` directory exists and has write permissions
3. Look for error messages in the application log at `~/.pyqt-app/logs/app.log`

### PyInstaller Build Errors

If you encounter errors when building with PyInstaller:

1. Try updating PyInstaller: `pip install --upgrade pyinstaller`
2. Use the build script with the update flag: `python build.py --update-pyinstaller`
3. Check that all dependencies are properly installed: `pip install -r requirements.txt`

## License

[License information]