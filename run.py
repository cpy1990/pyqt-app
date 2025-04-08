#!/usr/bin/env python3
"""
Standard Library Management System

This is the main entry point for running the application from the root directory.
"""
import os
import sys
import platform

# Windows下设置高DPI环境变量，在创建QApplication前必须设置
if platform.system() == "Windows":
    # 启用高DPI缩放
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"
    # 启用自动缩放
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"
    # 设置默认缩放因子为1.5（适合4K显示器）
    # 注意：这个设置会被配置文件中的设置覆盖
    os.environ["QT_SCALE_FACTOR"] = "1.5"

# Add the src directory to path
src_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
sys.path.append(src_dir)

# Import and run the application
from src.main import main

if __name__ == '__main__':
    sys.exit(main()) 