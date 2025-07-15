# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a PyQt5-based desktop application for PONA (Paraffins, Olefins, Naphthenes, Aromatics) analysis system. It provides a comprehensive chemical analysis platform with user management, standard library management, sample import, analysis processing, and report generation capabilities.

## Development Commands

### Running the Application
```bash
# Run the application in development mode
python run.py

# Run directly from src directory
python src/main.py
```

### Building the Application
```bash
# Clean build with current PyInstaller
python build.py --clean

# Clean build with updated PyInstaller
python build.py --clean --update-pyinstaller

# Manual build using spec file
pyinstaller run.spec --clean
```

### Testing PDF Conversion
```bash
# Test available PDF conversion methods (legacy)
python test_os_specific_conversion.py

# Test improved PDF conversion system
python test_pdf_conversion.py
```

### Dependencies
```bash
# Install all dependencies (works on all platforms)
pip install -r requirements.txt

# Optional: Run diagnostic script if you encounter issues
python install_pdf_deps.py
```

## Architecture

### Application Structure
The application follows a Model-View-Controller (MVC) architecture:

- **Entry Point**: `run.py` → `src/main.py`
- **Views**: Located in `src/views/` - UI components and pages
- **Controllers**: Located in `src/controllers/` - Business logic
- **Models**: Located in `src/models/` - Data models and persistence
- **Components**: Located in `src/components/` - Reusable UI components
- **Utils**: Located in `src/utils/` - Utility functions and helpers

### Key Components

#### Main Application Flow
1. **Login System**: User authentication via `LoginDialog`
2. **Main Window**: Central application window with sidebar navigation
3. **Page Navigation**: Stacked widget system for different functional areas
4. **Data Persistence**: User data stored in `~/.pyqt-app/`

#### Core Pages
- **User Management**: User creation and management
- **Standard Library**: Import and manage Excel-based standard libraries
- **Reference Library**: Calibration and reference peak management
- **Sample Import**: Import and process sample data
- **PONA Analysis**: Core analysis functionality
- **Report Management**: Generate and manage analysis reports

### Report Generation Architecture

The application uses a sophisticated report generation system:

#### Core Components
- **BaseReportGenerator**: Base class providing common functionality
- **ReportGenerationCoordinator**: Central orchestrator managing the entire pipeline
- **PONADataProcessor**: Handles data processing separate from report generation
- **PDFConverter**: Multi-method PDF conversion system

#### Specialized Report Generators
- **PONAReportGenerator**: Single-component analysis reports
- **OilCompositionReportGenerator**: Oil composition and carbon number analysis
- **CompoundRatioReportGenerator**: Compound ratio analysis
- **HeteroatomCompositionReportGenerator**: Heteroatom-containing compound analysis

#### PDF Conversion Strategy
The application uses a multi-layered PDF conversion approach:

**Windows Priority Order:**
1. **Microsoft Office COM** - Direct COM interface (most reliable)
2. **Embedded Converter** - Self-contained Python libraries
3. **LibreOffice** - External application fallback
4. **pypandoc** - LaTeX-based fallback

**macOS/Linux Priority Order:**
1. **LibreOffice** - Primary external application
2. **Embedded Converter** - Self-contained Python libraries  
3. **pypandoc** - LaTeX-based fallback

**Embedded Converter Components:**
- **reportlab** - Direct DOCX to PDF conversion with Chinese font support
- **docx2pdf** - Lightweight conversion wrapper
- **weasyprint** - HTML intermediate conversion
- All can be packaged with PyInstaller for distribution

## Data Storage

### User Data Location
- **macOS**: `~/.pyqt-app/`
- **Windows**: `C:\Users\<username>\.pyqt-app\`
- **Linux**: `~/.pyqt-app/`

### Data Files
- **Library Data**: `library_data.json` - Standard library metadata
- **Library Files**: `library_files/` - Actual Excel files
- **Configuration**: `config/` - Application settings
- **Logs**: `logs/app.log` - Application logs

### Data Migration
The application automatically migrates data from old resource-based storage to user data directory on first run.

## Resource Management

### Static Resources
- **Icons**: `resources/icons/` - Application icons and UI assets
- **Templates**: `resources/report_template/` - Word document templates for reports
- **Packaging**: Resources are bundled with PyInstaller for distribution

### Dynamic Resources
- **User Libraries**: Stored in user data directory
- **Generated Reports**: Saved to user-specified locations
- **Configuration**: User-specific settings and preferences

## Development Notes

### PyQt5 Specifics
- Uses PyQt5 for GUI framework
- High DPI scaling enabled for Windows compatibility
- Custom styling and themes applied globally
- Signal-slot architecture for component communication

### Key Utilities
- **Logger**: Centralized logging system with rotating file logs
- **Config Manager**: JSON-based configuration management
- **Resource Manager**: Handles resource paths in both development and packaged environments
- **Data Manager**: Handles data persistence and migration

### Error Handling
- Comprehensive error handling throughout the application
- User-friendly error dialogs with detailed logging
- Graceful degradation for missing dependencies

## Testing and Debugging

### Logging
- Logs are written to `~/.pyqt-app/logs/app.log`
- Log level configurable via constants
- Rotating log files with size limits

### Development Mode
- Set `APP_DEBUG=true` environment variable for debug mode
- Additional logging and error information available

### Common Issues
- **Data Loss**: Check `~/.pyqt-app/` directory permissions
- **PDF Conversion**: Verify LibreOffice or Office installation
- **Build Errors**: Update PyInstaller and dependencies

### Troubleshooting PDF Conversion Issues

#### Office Version Detection Problems
- The system now uses Windows registry lookup for Office detection
- Supports Office 365, 2019, 2016, 2013, 2010, and 2007
- Uses COM interface as primary method (no executable path required)
- Fallback to multiple executable path searches

#### Common Solutions
1. **Standard installation**: `pip install -r requirements.txt` (works on all platforms)
2. **Diagnostic tool**: Run `python install_pdf_deps.py` if you encounter issues
3. **Test conversion**: Run `python test_pdf_conversion.py` to verify functionality
4. **pywin32 notes**: 
   - Only installed on Windows automatically
   - Name refers to Win32 API, not 32-bit systems
   - Works on both 32-bit and 64-bit Windows
   - System falls back to embedded converter if unavailable

## External Dependencies

### Required for PDF Generation
- **LibreOffice**: Recommended for all platforms
- **Microsoft Office**: Windows only, provides best format preservation
- **pypandoc**: Fallback option, requires LaTeX installation

### Python Dependencies
- **PyQt5**: GUI framework
- **pandas**: Data manipulation
- **openpyxl**: Excel file handling
- **matplotlib/seaborn**: Chart generation
- **python-docx**: Word document generation
- **Pillow**: Image processing

### PDF Conversion Dependencies
- **reportlab**: Self-contained PDF generation with Chinese font support
- **pywin32**: Windows COM interface for Office
- **docx2pdf**: Lightweight DOCX to PDF conversion
- **weasyprint**: HTML to PDF conversion
- **pypandoc**: LaTeX-based conversion (requires external LaTeX)

## Packaging and Distribution

### PyInstaller Configuration
- Uses `run.spec` for packaging configuration
- Includes all resources and dependencies
- Platform-specific icons and settings
- Creates single executable or app bundle

### Build Process
- Automated via `build.py` script
- Handles icon creation and resource bundling
- Supports both development and production builds
- Cross-platform compatibility considerations