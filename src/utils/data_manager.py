import os
import json
import shutil
from PyQt5.QtCore import QObject, QDateTime
from src.utils.file_utils import ensure_dir, read_json_file, write_json_file
from src.utils.logger import get_logger
from src.utils.constants import LIBRARY_FILES_DIR, LIBRARY_DATA_FILE

logger = get_logger(__name__)


class DataManager(QObject):
    """Manager for data operations like loading and saving library data."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.libraries = []
        
        # Set up file paths using constants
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
            return write_json_file(self.data_file, self.libraries, indent=4)
        except Exception as e:
            logger.error(f"Error saving data: {e}")
            return False
    
    def add_library(self, source_file_path, sheet_names):
        """Add or update library entries from an Excel file."""
        # Get current timestamp
        current_datetime = QDateTime.currentDateTime().toString("yyyy/MM/dd hh:mm:ss")
        
        # Copy the Excel file to our application directory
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
            logger.error(f"Error saving Excel file: {e}")
            return False, 0, 0
        
        # Keep track of new and updated sheets
        new_sheets_count = 0
        updated_sheets_count = 0
        
        # Add each sheet as a separate library entry or update existing ones
        for sheet_name in sheet_names:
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
        
        return True, new_sheets_count, updated_sheets_count
    
    def delete_library(self, index):
        """Delete a library entry by index."""
        if 0 <= index < len(self.libraries):
            sheet_name = self.libraries[index]["name"]
            del self.libraries[index]
            self.save_data()
            return True, sheet_name
        return False, ""
    
    def get_libraries(self, reload=False):
        """Get all library entries.
        
        Args:
            reload (bool): Whether to force reload data from disk
        """
        # 如果要求重新加载，则从文件系统重新读取数据
        if reload:
            self.load_data()
            
        return self.libraries
    
    def get_library(self, index):
        """Get a specific library entry by index."""
        if 0 <= index < len(self.libraries):
            return self.libraries[index]
        return None 