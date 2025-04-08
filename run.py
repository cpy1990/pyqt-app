#!/usr/bin/env python3
import os
import sys

# Add the src directory to path
src_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
sys.path.append(src_dir)

# Import and run the application
from main import StandardLibraryApp
from PyQt5.QtWidgets import QApplication

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = StandardLibraryApp()
    ex.show()
    sys.exit(app.exec_()) 