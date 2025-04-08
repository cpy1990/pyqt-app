"""
Settings dialog module.

This module provides a dialog for configuring application settings,
including display, paths, and other preferences.
"""
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, 
                            QWidget, QLabel, QSpinBox, QDoubleSpinBox, 
                            QComboBox, QCheckBox, QPushButton, QGroupBox,
                            QFormLayout, QDialogButtonBox, QMessageBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from src.utils.config_manager import ConfigManager
from src.utils.logger import get_logger
from src.utils.constants import DEFAULT_CONFIG

logger = get_logger(__name__)


class SettingsDialog(QDialog):
    """Dialog for configuring application settings."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.config_manager = ConfigManager()
        self.original_settings = self.config_manager.get_all()
        self.temp_settings = self.original_settings.copy()
        
        self.has_changed = False
        self.requires_restart = False
        
        self.setup_ui()
    
    def setup_ui(self):
        """Set up the dialog UI."""
        self.setWindowTitle("设置")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        
        # Create main layout
        main_layout = QVBoxLayout(self)
        
        # Create tab widget
        self.tab_widget = QTabWidget()
        
        # Create tabs
        self.create_display_tab()
        self.create_paths_tab()
        self.create_advanced_tab()
        
        # Add tab widget to main layout
        main_layout.addWidget(self.tab_widget)
        
        # Add buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply | QDialogButtonBox.Reset
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        button_box.button(QDialogButtonBox.Apply).clicked.connect(self.apply_settings)
        button_box.button(QDialogButtonBox.Reset).clicked.connect(self.reset_settings)
        
        main_layout.addWidget(button_box)
    
    def create_display_tab(self):
        """Create the display settings tab."""
        display_tab = QWidget()
        layout = QVBoxLayout(display_tab)
        
        # Font settings group
        font_group = QGroupBox("字体设置")
        font_layout = QFormLayout(font_group)
        
        # Font family combo box
        self.font_family_combo = QComboBox()
        self.font_family_combo.addItems(["Arial", "Helvetica", "Times New Roman", "Courier New", "Verdana", "宋体", "黑体", "微软雅黑"])
        self.font_family_combo.setCurrentText(self.config_manager.get("display", "font_family", "Arial"))
        self.font_family_combo.currentTextChanged.connect(lambda text: self.update_setting("display", "font_family", text))
        font_layout.addRow("字体:", self.font_family_combo)
        
        # Font size spin box
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 24)
        self.font_size_spin.setSingleStep(1)
        self.font_size_spin.setValue(self.config_manager.get("display", "font_size", 11))
        self.font_size_spin.valueChanged.connect(lambda value: self.update_setting("display", "font_size", value))
        font_layout.addRow("字体大小:", self.font_size_spin)
        
        layout.addWidget(font_group)
        
        # High DPI settings group
        dpi_group = QGroupBox("高分辨率显示设置")
        dpi_layout = QFormLayout(dpi_group)
        
        # Enable high DPI checkbox
        self.high_dpi_checkbox = QCheckBox()
        self.high_dpi_checkbox.setChecked(self.config_manager.get("display", "high_dpi_enabled", True))
        self.high_dpi_checkbox.stateChanged.connect(lambda state: self.update_setting("display", "high_dpi_enabled", bool(state)))
        dpi_layout.addRow("启用高DPI缩放:", self.high_dpi_checkbox)
        
        # Auto scale checkbox
        self.auto_scale_checkbox = QCheckBox()
        self.auto_scale_checkbox.setChecked(self.config_manager.get("display", "auto_scale", True))
        self.auto_scale_checkbox.stateChanged.connect(lambda state: self.update_setting("display", "auto_scale", bool(state)))
        self.auto_scale_checkbox.stateChanged.connect(self.toggle_scale_factor)
        dpi_layout.addRow("自动调整缩放比例:", self.auto_scale_checkbox)
        
        # Scale factor spin box
        self.scale_factor_spin = QDoubleSpinBox()
        self.scale_factor_spin.setRange(0.5, 3.0)
        self.scale_factor_spin.setSingleStep(0.1)
        self.scale_factor_spin.setDecimals(1)
        self.scale_factor_spin.setValue(self.config_manager.get("display", "scale_factor", 1.0))
        self.scale_factor_spin.valueChanged.connect(lambda value: self.update_setting("display", "scale_factor", value))
        dpi_layout.addRow("缩放比例:", self.scale_factor_spin)
        
        # Set scale factor enabled based on auto scale
        self.toggle_scale_factor(self.auto_scale_checkbox.isChecked())
        
        layout.addWidget(dpi_group)
        
        # UI elements visibility
        ui_group = QGroupBox("界面元素")
        ui_layout = QFormLayout(ui_group)
        
        # Show toolbar checkbox
        self.toolbar_checkbox = QCheckBox()
        self.toolbar_checkbox.setChecked(self.config_manager.get("display", "show_toolbar", True))
        self.toolbar_checkbox.stateChanged.connect(lambda state: self.update_setting("display", "show_toolbar", bool(state)))
        ui_layout.addRow("显示工具栏:", self.toolbar_checkbox)
        
        # Show statusbar checkbox
        self.statusbar_checkbox = QCheckBox()
        self.statusbar_checkbox.setChecked(self.config_manager.get("display", "show_statusbar", True))
        self.statusbar_checkbox.stateChanged.connect(lambda state: self.update_setting("display", "show_statusbar", bool(state)))
        ui_layout.addRow("显示状态栏:", self.statusbar_checkbox)
        
        layout.addWidget(ui_group)
        
        # Add spacer
        layout.addStretch()
        
        # Add to tab widget
        self.tab_widget.addTab(display_tab, "显示")
    
    def create_paths_tab(self):
        """Create the paths settings tab."""
        paths_tab = QWidget()
        layout = QVBoxLayout(paths_tab)
        
        # Paths settings group
        paths_group = QGroupBox("路径设置")
        paths_layout = QFormLayout(paths_group)
        
        # Add note about paths
        note_label = QLabel("注意: 路径设置在此版本中暂不可修改")
        note_label.setStyleSheet("color: gray; font-style: italic;")
        paths_layout.addRow(note_label)
        
        layout.addWidget(paths_group)
        
        # Add spacer
        layout.addStretch()
        
        # Add to tab widget
        self.tab_widget.addTab(paths_tab, "路径")
    
    def create_advanced_tab(self):
        """Create the advanced settings tab."""
        advanced_tab = QWidget()
        layout = QVBoxLayout(advanced_tab)
        
        # Logging settings group
        logging_group = QGroupBox("日志设置")
        logging_layout = QFormLayout(logging_group)
        
        # Log level combo
        self.log_level_combo = QComboBox()
        self.log_level_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        self.log_level_combo.setCurrentText(self.config_manager.get("advanced", "log_level", "INFO"))
        self.log_level_combo.currentTextChanged.connect(lambda text: self.update_setting("advanced", "log_level", text))
        logging_layout.addRow("日志级别:", self.log_level_combo)
        
        layout.addWidget(logging_group)
        
        # Auto save settings group
        autosave_group = QGroupBox("自动保存设置")
        autosave_layout = QFormLayout(autosave_group)
        
        # Auto save checkbox
        self.autosave_checkbox = QCheckBox()
        self.autosave_checkbox.setChecked(self.config_manager.get("advanced", "auto_save", True))
        self.autosave_checkbox.stateChanged.connect(lambda state: self.update_setting("advanced", "auto_save", bool(state)))
        self.autosave_checkbox.stateChanged.connect(self.toggle_autosave_interval)
        autosave_layout.addRow("启用自动保存:", self.autosave_checkbox)
        
        # Auto save interval spin box
        self.autosave_interval_spin = QSpinBox()
        self.autosave_interval_spin.setRange(30, 3600)
        self.autosave_interval_spin.setSingleStep(30)
        self.autosave_interval_spin.setSuffix(" 秒")
        self.autosave_interval_spin.setValue(self.config_manager.get("advanced", "auto_save_interval", 300))
        self.autosave_interval_spin.valueChanged.connect(lambda value: self.update_setting("advanced", "auto_save_interval", value))
        autosave_layout.addRow("自动保存间隔:", self.autosave_interval_spin)
        
        # Set auto save interval enabled based on auto save
        self.toggle_autosave_interval(self.autosave_checkbox.isChecked())
        
        layout.addWidget(autosave_group)
        
        # Add reset button
        reset_section = QGroupBox("重置选项")
        reset_layout = QVBoxLayout(reset_section)
        
        reset_button = QPushButton("恢复默认设置")
        reset_button.clicked.connect(self.reset_to_defaults)
        reset_layout.addWidget(reset_button)
        
        layout.addWidget(reset_section)
        
        # Add spacer
        layout.addStretch()
        
        # Add to tab widget
        self.tab_widget.addTab(advanced_tab, "高级")
    
    def toggle_scale_factor(self, auto_scale):
        """Enable or disable scale factor spin box based on auto scale checkbox."""
        self.scale_factor_spin.setEnabled(not bool(auto_scale))
    
    def toggle_autosave_interval(self, auto_save):
        """Enable or disable auto save interval spin box based on auto save checkbox."""
        self.autosave_interval_spin.setEnabled(bool(auto_save))
    
    def update_setting(self, section, key, value):
        """Update a setting in the temporary config."""
        if section not in self.temp_settings:
            self.temp_settings[section] = {}
        
        # Check if value has changed
        if section in self.original_settings and key in self.original_settings[section]:
            if self.original_settings[section][key] != value:
                self.has_changed = True
                
                # Check if this change requires a restart
                if (section == "display" and key in ["high_dpi_enabled", "scale_factor", "font_family"]) or \
                   (section == "advanced" and key == "log_level"):
                    self.requires_restart = True
        
        self.temp_settings[section][key] = value
    
    def reset_settings(self):
        """Reset settings to original values."""
        self.temp_settings = self.original_settings.copy()
        self.reload_ui_values()
        self.has_changed = False
        self.requires_restart = False
    
    def reset_to_defaults(self):
        """Reset settings to default values."""
        result = QMessageBox.question(
            self,
            "确认重置",
            "确定要将所有设置重置为默认值吗？此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if result == QMessageBox.Yes:
            self.temp_settings = DEFAULT_CONFIG.copy()
            self.reload_ui_values()
            self.has_changed = True
            self.requires_restart = True
    
    def reload_ui_values(self):
        """Reload UI values from temp settings."""
        # Display tab
        self.font_family_combo.setCurrentText(self.temp_settings["display"].get("font_family", "Arial"))
        self.font_size_spin.setValue(self.temp_settings["display"].get("font_size", 11))
        self.high_dpi_checkbox.setChecked(self.temp_settings["display"].get("high_dpi_enabled", True))
        self.auto_scale_checkbox.setChecked(self.temp_settings["display"].get("auto_scale", True))
        self.scale_factor_spin.setValue(self.temp_settings["display"].get("scale_factor", 1.0))
        self.toolbar_checkbox.setChecked(self.temp_settings["display"].get("show_toolbar", True))
        self.statusbar_checkbox.setChecked(self.temp_settings["display"].get("show_statusbar", True))
        
        # Advanced tab
        self.log_level_combo.setCurrentText(self.temp_settings["advanced"].get("log_level", "INFO"))
        self.autosave_checkbox.setChecked(self.temp_settings["advanced"].get("auto_save", True))
        self.autosave_interval_spin.setValue(self.temp_settings["advanced"].get("auto_save_interval", 300))
        
        # Update enabled states
        self.toggle_scale_factor(self.auto_scale_checkbox.isChecked())
        self.toggle_autosave_interval(self.autosave_checkbox.isChecked())
    
    def apply_settings(self):
        """Apply the settings without closing the dialog."""
        if not self.has_changed:
            return
        
        # Save settings
        self.config_manager.set_all(self.temp_settings)
        self.config_manager.save_config()
        
        # Update original settings
        self.original_settings = self.temp_settings.copy()
        
        # Reset change flag
        self.has_changed = False
        
        # Show restart message if needed
        if self.requires_restart:
            QMessageBox.information(
                self,
                "需要重启",
                "部分设置更改需要重启应用程序才能生效。",
                QMessageBox.Ok
            )
    
    def accept(self):
        """Handle dialog acceptance."""
        self.apply_settings()
        super().accept()
    
    def reject(self):
        """Handle dialog rejection."""
        if self.has_changed:
            result = QMessageBox.question(
                self,
                "放弃更改",
                "你有未保存的更改。确定要放弃这些更改吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if result == QMessageBox.No:
                return
        
        super().reject() 