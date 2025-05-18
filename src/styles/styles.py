class Styles:
    """Central storage for application styles to maintain consistency."""
    
    # Main application styling
    MAIN_BACKGROUND = "background-color: #F5F7FA;"
    
    # Sidebar styling
    SIDEBAR_STYLE = """
        QListWidget {
            background-color: #354052;
            color: white;
            border: none;
            outline: none;
            font-size: 16px;
        }
        
        QListWidget::item {
            padding: 15px 10px;
            border-bottom: 1px solid #2D384A;
        }
        
        QListWidget::item:hover {
            background-color: #2D384A;
        }
        
        QListWidget::item:selected {
            background-color: #2196F3;
            border-left: 4px solid #0D47A1;
        }
    """
    
    # Table styling
    TABLE_STYLE = """
        QTableWidget {
            border: none;
            background-color: white;
            gridline-color: #e0e0e0;
        }
        
        QTableWidget::item {
            padding: 5px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        QHeaderView::section {
            background-color: #f0f0f0;
            border: none;
            border-right: 1px solid #d0d0d0;
            border-bottom: 1px solid #d0d0d0;
            padding: 5px;
            font-weight: bold;
        }
    """
    
    # Header styling
    HEADER_STYLE = "background-color: white; border-bottom: 1px solid #e0e0e0;"
    
    # Button styling
    PRIMARY_BUTTON_STYLE = """
        QPushButton {
            background-color: #2196F3;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 8px 16px;
            font-weight: bold;
        }
        
        QPushButton:hover {
            background-color: #1E88E5;
        }
        
        QPushButton:pressed {
            background-color: #1976D2;
        }
    """
    
    DANGER_BUTTON_STYLE = """
        QPushButton {
            background-color: #F44336;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 5px 10px;
            font-weight: bold;
        }
        
        QPushButton:hover {
            background-color: #E53935;
        }
        
        QPushButton:pressed {
            background-color: #D32F2F;
        }
    """
    
    SUCCESS_BUTTON_STYLE = """
        QPushButton {
            background-color: #4CAF50;
            color: white;
            border: none;
            border-radius: 4px;
            padding: 5px 10px;
            font-weight: bold;
        }
        
        QPushButton:hover {
            background-color: #43A047;
        }
        
        QPushButton:pressed {
            background-color: #388E3C;
        }
    """
    
    # Custom ScrollBar styling
    SCROLLBAR_STYLE = """
        QScrollBar:horizontal {
            border: none;
            background: #F0F0F0;
            height: 10px;
            margin: 0px 0px 0px 0px;
        }

        QScrollBar::handle:horizontal {
            background: #CDCDCD;
            min-width: 20px;
            border-radius: 5px;
        }

        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
            width: 0px;
            height: 0px;
        }
        
        QScrollBar:vertical {
            border: none;
            background: #F0F0F0;
            width: 10px;
            margin: 0px 0px 0px 0px;
        }

        QScrollBar::handle:vertical {
            background: #CDCDCD;
            min-height: 20px;
            border-radius: 5px;
        }

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            width: 0px;
            height: 0px;
        }
    """
    
    # Placeholder content styling
    PLACEHOLDER_CONTENT_STYLE = """
        background-color: white;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 20px;
    """
    
    PLACEHOLDER_TEXT_STYLE = """
        color: #757575;
        font-size: 18px;
    """
    
    # Card styling
    CARD_STYLE = """
        background-color: white;
        border-radius: 8px;
        box-shadow: 0px 2px 4px rgba(0, 0, 0, 0.1);
        padding: 20px;
    """
    
    # Title and text styles
    TITLE_STYLE = "color: #354052; font-size: 24px; font-weight: bold;"
    SUBTITLE_STYLE = "color: #7F8FA4; font-size: 16px;" 