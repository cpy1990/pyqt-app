#!/usr/bin/env python3
"""
Script to create basic icon files for the application.
"""
import os
from PIL import Image, ImageDraw

def create_icon(size, output_path):
    """Create a simple icon with the given size."""
    # Create a new image with a white background
    img = Image.new('RGBA', (size, size), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    
    # Draw a simple square with rounded corners
    margin = size // 8
    draw.rounded_rectangle(
        [(margin, margin), (size - margin, size - margin)],
        radius=size // 4,
        fill=(52, 152, 219)  # Blue color
    )
    
    # Save the image
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    img.save(output_path)

def main():
    """Create icons for all platforms."""
    # Create icons directory if it doesn't exist
    os.makedirs('resources/icons', exist_ok=True)
    
    # Create PNG icon (used for Linux and as base for other formats)
    create_icon(512, 'resources/icons/app_icon.png')
    
    # Note: For macOS (.icns) and Windows (.ico) files, you'll need to use
    # external tools to convert the PNG to the appropriate format.
    # Here we'll just create a copy of the PNG with the correct extension
    # to allow the build to proceed.
    
    # For macOS
    if os.path.exists('resources/icons/app_icon.png'):
        with open('resources/icons/app_icon.icns', 'wb') as f:
            with open('resources/icons/app_icon.png', 'rb') as png:
                f.write(png.read())
    
    # For Windows
    if os.path.exists('resources/icons/app_icon.png'):
        with open('resources/icons/app_icon.ico', 'wb') as f:
            with open('resources/icons/app_icon.png', 'rb') as png:
                f.write(png.read())
    
    print("Basic icon files created. For production use, you should:")
    print("1. Create proper .icns files for macOS using iconutil")
    print("2. Create proper .ico files for Windows using a tool like ImageMagick")
    print("3. Replace the placeholder icons with your actual application icons")

if __name__ == "__main__":
    main() 