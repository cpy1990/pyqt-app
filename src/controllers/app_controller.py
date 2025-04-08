import os
import shutil
from PyQt5.QtCore import QObject, QDateTime

from src.utils.constants import LIBRARY_FILES_DIR, LIBRARY_DATA_FILE, RESOURCES_DIR, IS_FROZEN
from src.utils.file_utils import ensure_dir, read_json_file, write_json_file
from src.utils.logger import get_logger
from src.dialogs import AddLibraryDialog, ConfirmDialog, MessageDialog

logger = get_logger(__name__)


class AppController(QObject):
    """Controller class for handling application logic."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.libraries = []
        self.data_dir = LIBRARY_FILES_DIR
        self.data_file = LIBRARY_DATA_FILE
        
        # Create the library files directory if it doesn't exist
        ensure_dir(self.data_dir)
        
        # Check for data in old location and migrate if needed
        self._migrate_data_if_needed()
        
        # Load data on initialization
        self.load_data()
    
    def _migrate_data_if_needed(self):
        """Migrate data from old location to new user data location if needed."""
        try:
            # Old data locations (inside app resources)
            old_data_dir = os.path.join(RESOURCES_DIR, "library_files")
            old_data_file = os.path.join(RESOURCES_DIR, "library_data.json")
            
            # Check if old data file exists and new one doesn't
            if os.path.exists(old_data_file) and not os.path.exists(self.data_file):
                logger.info("Found data in old location, migrating to new location")
                
                # Copy the data file
                shutil.copy2(old_data_file, self.data_file)
                logger.info(f"Migrated data file from {old_data_file} to {self.data_file}")
                
                # Read the old data to get file paths
                old_data = read_json_file(old_data_file, default=[])
                
                # Copy any Excel files that exist
                if os.path.exists(old_data_dir):
                    for item in os.listdir(old_data_dir):
                        old_path = os.path.join(old_data_dir, item)
                        new_path = os.path.join(self.data_dir, item)
                        
                        if os.path.isfile(old_path):
                            shutil.copy2(old_path, new_path)
                            logger.info(f"Migrated file from {old_path} to {new_path}")
                
                # Update file paths in the data
                if old_data:
                    for library in old_data:
                        if 'file_path' in library and library['file_path']:
                            if old_data_dir in library['file_path']:
                                library['file_path'] = library['file_path'].replace(old_data_dir, self.data_dir)
                    
                    # Save updated data
                    write_json_file(self.data_file, old_data, indent=4)
                    logger.info("Updated file paths in migrated data")
        except Exception as e:
            logger.error(f"Error during data migration: {e}")
    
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
                        old_resources_path = os.path.join(RESOURCES_DIR, "library_files")
                        if old_resources_path in library['file_path']:
                            old_path = library['file_path']
                            library['file_path'] = old_path.replace(old_resources_path, self.data_dir)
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
            # Ensure directory exists before saving
            ensure_dir(os.path.dirname(self.data_file))
            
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
                # Ensure the destination directory exists
                ensure_dir(self.data_dir)
                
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
                MessageDialog.success(parent, '成功', f'已成功添加 {new_sheets_count} 个新 sheet，更新 {updated_sheets_count} 个已有 sheet')
            elif new_sheets_count > 0:
                MessageDialog.success(parent, '成功', f'已成功添加 {new_sheets_count} 个 sheet')
            else:
                MessageDialog.success(parent, '成功', f'已成功更新 {updated_sheets_count} 个已有 sheet')
                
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
                    MessageDialog.success(parent, '成功', f'文件已保存至 {save_path}')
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
                MessageDialog.success(parent, '成功', f'Sheet "{sheet_name}" 已成功删除')
                return True
        
        return False 