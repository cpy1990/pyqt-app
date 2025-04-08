#!/usr/bin/env python3
"""
Standard Library Management System

This is the main entry point for running the application from the root directory.
"""
import os
import sys

# Add the src directory to path
src_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
sys.path.append(src_dir)

# Import and run the application
from src.main import main

if __name__ == '__main__':
    sys.exit(main()) 