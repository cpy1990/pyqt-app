import os
import shutil
from PyQt5.QtCore import QObject, QDateTime

from src.utils.constants import LIBRARY_FILES_DIR, LIBRARY_DATA_FILE
from src.utils.file_utils import ensure_dir, read_json_file, write_json_file
from src.utils.logger import get_logger
from src.dialogs import AddLibraryDialog, ConfirmDialog, MessageDialog
from src.utils.data_manager import DataManager
from src.utils.config_manager import ConfigManager
from src.utils.dialog_utils import show_success

logger = get_logger(__name__)
config_manager = ConfigManager()


class AppController(QObject):
    """Controller class for handling application logic."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.libraries = []
        self.data_dir = LIBRARY_FILES_DIR
        self.data_file = LIBRARY_DATA_FILE
        
        # Create the library files directory if it doesn't exist
        ensure_dir(self.data_dir)
        
        # Load data on initialization
        self.load_data()
    
    def load_data(self):
        """Load library data from JSON file."""
        try:
            if os.path.exists(self.data_file):
                loaded_libraries = read_json_file(self.data_file, default=[])
                if loaded_libraries is None:
                    loaded_libraries = []
                    
                # Verify file paths exist for each entry
                for library in loaded_libraries:
                    if 'file_path' in library and library['file_path']:
                        # Update paths to the new location if they still point to the old location
                        if '/src/library_files/' in library['file_path']:
                            old_path = library['file_path']
                            library['file_path'] = old_path.replace('/src/library_files/', '/resources/library_files/')
                            logger.info(f"Updated path from {old_path} to {library['file_path']}")
                            
                        if not os.path.exists(library['file_path']):
                            logger.warning(f"File '{library['file_path']}' does not exist, sheet cannot be downloaded")
                            # Keep the entry but mark file path as invalid
                            library['file_path'] = ''
                
                self.libraries = loaded_libraries
                logger.info(f"Loaded {len(self.libraries)} library entries")
                return True
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            self.libraries = []
            return False
    
    def save_data(self):
        """Save library data to JSON file."""
        try:
            write_json_file(self.data_file, self.libraries, indent=4)
            logger.info(f"Saved {len(self.libraries)} library entries")
            return True
        except Exception as e:
            logger.error(f"Error saving data: {e}")
            return False
    
    def get_libraries(self):
        """Get all library entries."""
        return self.libraries
    
    def show_add_library_dialog(self, parent):
        """Show dialog for adding a new library."""
        dialog = AddLibraryDialog(parent)
        result = dialog.exec_()
        
        if result == dialog.Accepted:
            # Get the current timestamp for all sheets
            current_datetime = QDateTime.currentDateTime().toString("yyyy/MM/dd hh:mm:ss")
            
            if not dialog.sheet_names:
                MessageDialog.warning(parent, '警告', '无法解析Excel文件中的sheet')
                return
            
            # Copy the Excel file to our application directory
            source_file_path = dialog.file_path
            file_name = os.path.basename(source_file_path)
            # Add timestamp to avoid overwriting files with the same name
            timestamp = QDateTime.currentDateTime().toString("yyyyMMdd_hhmmss")
            saved_file_name = f"{timestamp}_{file_name}"
            saved_file_path = os.path.join(self.data_dir, saved_file_name)
            
            try:
                # Copy the original file to our application directory
                shutil.copy2(source_file_path, saved_file_path)
                logger.info(f"Copied {source_file_path} to {saved_file_path}")
            except Exception as e:
                error_msg = f'保存Excel文件时出错: {str(e)}'
                logger.error(error_msg)
                MessageDialog.error(parent, '错误', error_msg)
                return False, 0, 0
            
            # Keep track of new and updated sheets
            new_sheets_count = 0
            updated_sheets_count = 0
            
            # Add each sheet as a separate library entry or update existing ones
            for sheet_name in dialog.sheet_names:
                # Check if the sheet name already exists
                existing_sheet_index = -1
                for i, library in enumerate(self.libraries):
                    if library['name'] == sheet_name:
                        existing_sheet_index = i
                        break
                
                if existing_sheet_index >= 0:
                    # Update existing sheet's date and file path
                    self.libraries[existing_sheet_index]['date'] = current_datetime
                    self.libraries[existing_sheet_index]['file_path'] = saved_file_path
                    self.libraries[existing_sheet_index]['original_file_path'] = source_file_path
                    updated_sheets_count += 1
                else:
                    # Add new sheet entry
                    new_library = {
                        'name': sheet_name,
                        'date': current_datetime,
                        'file_path': saved_file_path,
                        'original_file_path': source_file_path
                    }
                    self.libraries.append(new_library)
                    new_sheets_count += 1
            
            # Save changes
            self.save_data()
            
            # Display appropriate message based on what happened
            if new_sheets_count > 0 and updated_sheets_count > 0:
                show_success(f'已成功添加 {new_sheets_count} 个新 sheet，更新 {updated_sheets_count} 个已有 sheet', parent)
            elif new_sheets_count > 0:
                show_success(f'已成功添加 {new_sheets_count} 个 sheet', parent)
            else:
                show_success(f'已成功更新 {updated_sheets_count} 个已有 sheet', parent)
                
            return True, new_sheets_count, updated_sheets_count
        
        return False, 0, 0
    
    def download_library(self, row, parent):
        """Download the library file."""
        if 0 <= row < len(self.libraries):
            library = self.libraries[row]
            
            if not library['file_path']:
                MessageDialog.warning(parent, '警告', '没有可用的源文件')
                return False
            
            # Verify file still exists in our local storage
            if not os.path.exists(library['file_path']):
                MessageDialog.warning(parent, '警告', '存储的文件不存在或已被删除')
                return False
            
            # Open file dialog to select save location
            from PyQt5.QtWidgets import QFileDialog
            
            # Use original file name without timestamp for better user experience
            if 'original_file_path' in library and library['original_file_path']:
                suggested_name = os.path.basename(library['original_file_path'])
            else:
                suggested_name = os.path.basename(library['file_path'])
            
            save_path, _ = QFileDialog.getSaveFileName(
                parent, 
                '保存文件', 
                suggested_name, 
                'Excel Files (*.xlsx *.xls);;All Files (*)'
            )
            
            if save_path:
                try:
                    # Copy the file to the destination
                    shutil.copy2(library['file_path'], save_path)
                    show_success(f'文件已保存至 {save_path}', parent)
                    return True
                except Exception as e:
                    MessageDialog.error(parent, '错误', f'保存文件时出错: {str(e)}')
            
        return False
    
    def delete_library(self, row, parent):
        """Delete a library entry."""
        if 0 <= row < len(self.libraries):
            library = self.libraries[row]
            
            # Show confirmation dialog
            sheet_name = library["name"]
            confirm_dialog = ConfirmDialog('确认删除', f'确定要删除标准库中的 Sheet "{sheet_name}" 吗?', parent)
            result = confirm_dialog.exec_()
            
            if result == confirm_dialog.Accepted:
                del self.libraries[row]
                self.save_data()
                show_success(f'Sheet "{sheet_name}" 已成功删除', parent)
                return True
        
        return False
        
    def _is_sheet_exists(self, name):
        """Check if sheet with given name exists.
        
        Args:
            name: Sheet name to check
            
        Returns:
            bool: True if sheet exists, False otherwise
        """
        for item in self.libraries:
            if item["name"] == name:
                return True
        return False 