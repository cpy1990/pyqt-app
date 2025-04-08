#!/usr/bin/env python3
"""
Build script for creating executable versions of the application.
"""
import os
import sys
import shutil
import platform
import subprocess
import argparse
from pathlib import Path

def clean_build_directories():
    """Clean up existing build and dist directories."""
    for dir_name in ['build', 'dist']:
        if os.path.exists(dir_name):
            print(f"Removing {dir_name} directory")
            shutil.rmtree(dir_name)
    
    # Also clean up any .spec files if we're not using our custom one
    if not os.path.exists('pyqt-app.spec'):
        for file in Path('.').glob('*.spec'):
            print(f"Removing {file}")
            os.remove(file)

def create_icons():
    """Create icon files if they don't exist."""
    try:
        # Check if we have Pillow installed
        import PIL
    except ImportError:
        print("Installing Pillow for icon creation...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'Pillow'])
    
    # Check if any icon files exist
    icon_files = [
        'resources/icons/app_icon.png',
        'resources/icons/app_icon.icns',
        'resources/icons/app_icon.ico'
    ]
    
    if not any(os.path.exists(f) for f in icon_files):
        print("No icon files found. Creating basic icons...")
        subprocess.check_call([sys.executable, 'create_icons.py'])
    else:
        print("Icon files already exist.")

def ensure_pyinstaller(update=False):
    """Ensure PyInstaller is installed and up-to-date."""
    try:
        # Check if PyInstaller is installed
        import PyInstaller
        
        if update:
            print("Updating PyInstaller to the latest version...")
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--upgrade', 'pyinstaller'])
            
            # Re-import to get the updated version
            import importlib
            importlib.reload(PyInstaller)
        
        print(f"Using PyInstaller version: {PyInstaller.__version__}")
        
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])
        
        # Now import to get the version
        import PyInstaller
        print(f"Installed PyInstaller version: {PyInstaller.__version__}")

def get_pyinstaller_command():
    """Get the PyInstaller command based on platform and available spec files."""
    # Use our spec file if it exists
    if os.path.exists('pyqt-app.spec'):
        return ['pyinstaller', 'pyqt-app.spec']
    
    # Build the command based on the platform
    cmd = ['pyinstaller', '--noconfirm', '--name=PyQt-App']
    
    # Add platform-specific options
    if platform.system() == 'Darwin':  # macOS
        cmd.extend(['--windowed', '--icon=resources/icons/app_icon.icns'])
        cmd.append('--add-data=resources:resources')
    elif platform.system() == 'Windows':  # Windows
        cmd.extend(['--windowed', '--icon=resources/icons/app_icon.ico'])
        cmd.append('--add-data=resources;resources')
    else:  # Linux
        cmd.extend(['--windowed', '--icon=resources/icons/app_icon.png'])
        cmd.append('--add-data=resources:resources')
    
    # Add the main script
    cmd.append('run.py')
    
    return cmd

def run_pyinstaller(update_pyinstaller=False):
    """Run PyInstaller with the appropriate command."""
    # Make sure PyInstaller is installed and optionally updated
    ensure_pyinstaller(update=update_pyinstaller)
    
    print("\nRunning PyInstaller...")
    
    # Get the appropriate command
    cmd = get_pyinstaller_command()
    print(f"Command: {' '.join(cmd)}")
    
    try:
        # Run the command
        subprocess.check_call(cmd)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running PyInstaller: {e}")
        
        if not update_pyinstaller:
            print("\nTrying again with updated PyInstaller...")
            return run_pyinstaller(update_pyinstaller=True)
        
        return False

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description="Build the PyQt application.")
    parser.add_argument('--clean', action='store_true', 
                        help='Clean build directories before building')
    parser.add_argument('--update-pyinstaller', action='store_true',
                        help='Update PyInstaller to the latest version before building')
    parser.add_argument('--skip-icons', action='store_true',
                        help='Skip icon creation')
    
    return parser.parse_args()

def main():
    """Main entry point."""
    args = parse_arguments()
    
    print("Building PyQt Application")
    print("=" * 50)
    
    # Clean up directories if requested
    if args.clean:
        clean_build_directories()
    
    # Create icons if needed
    if not args.skip_icons:
        create_icons()
    
    # Run PyInstaller
    success = run_pyinstaller(update_pyinstaller=args.update_pyinstaller)
    
    if success:
        print("\nBuild complete!")
        
        # Show output location based on platform
        if platform.system() == 'Darwin':
            print(f"Application bundle is at: {os.path.abspath('dist/PyQt-App.app')}")
        elif platform.system() == 'Windows':
            print(f"Application is at: {os.path.abspath('dist/PyQt-App/PyQt-App.exe')}")
        else:
            print(f"Application is at: {os.path.abspath('dist/PyQt-App/PyQt-App')}")
        
        return 0
    else:
        print("\nBuild failed! Please check the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 