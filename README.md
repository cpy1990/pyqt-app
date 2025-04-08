# PyQt 标准库管理系统

一个简单的桌面应用程序，用于管理标准库文件。这个应用程序使用 PyQt5 构建，提供了一个直观的用户界面，允许用户导入、下载和删除标准库。

## 功能

- 查看当前系统中的标准库列表
- 添加新的标准库文件
- 下载已有的标准库文件
- 删除不需要的标准库

## 界面预览

应用程序主界面包括：
- 左侧导航栏：提供不同功能页面的切换
- 右侧内容区：显示当前选中功能的内容
- 内容区上方：操作按钮，如"新增标准库"
- 内容区中部：数据显示区域，如标准库列表表格

## 技术要求

- Python 3.6+
- PyQt5

## 安装依赖

```bash
pip install -r requirements.txt
```

## 运行应用程序

从项目根目录运行以下命令：

```bash
python run.py
```

或者从src目录运行：

```bash
python main.py
```

## 使用说明

### 添加新标准库

1. 点击界面右上角的"新增标准库"按钮
2. 在弹出的对话框中选择Excel文件
3. 点击"确定"按钮添加标准库，系统会自动导入文件中的所有sheet

### 下载标准库文件

1. 在表格中找到要下载的标准库
2. 点击对应行的"下载源文件"按钮
3. 选择保存位置后点击保存

### 删除标准库

1. 在表格中找到要删除的标准库
2. 点击对应行的"删除"按钮
3. 在确认对话框中点击"是"确认删除

## 项目结构

```
pyqt-app/
├── README.md
├── requirements.txt
├── run.py                    # 快速启动脚本
├── resources/
│   └── library_files/        # 存储导入的标准库文件
│       └── library_data.json # 标准库数据文件
└── src/
    ├── components/           # UI组件
    │   ├── library_page.py   # 标准库页面组件
    │   ├── library_table.py  # 标准库表格组件
    │   ├── placeholder_page.py # 功能开发中页面组件
    │   └── sidebar.py        # 侧边栏导航组件
    ├── controllers/          # 控制器
    │   └── app_controller.py # 应用程序控制器
    ├── dialogs/              # 对话框组件
    │   ├── __init__.py
    │   ├── add_library_dialog.py
    │   ├── confirm_dialog.py
    │   └── message_dialog.py
    ├── utils/                # 工具模块
    │   ├── config_manager.py # 配置管理器
    │   ├── constants.py      # 常量定义
    │   ├── file_utils.py     # 文件工具
    │   └── logger.py         # 日志工具
    ├── views/                # 视图
    │   └── main_window.py    # 主窗口视图
    └── main.py               # 主应用程序入口
```

## 架构设计

本应用程序采用MVC（Model-View-Controller）架构设计：

1. **Model（模型）**：负责数据管理，如标准库数据的加载、保存
2. **View（视图）**：负责UI展示，包括主窗口、表格、侧边栏等组件
3. **Controller（控制器）**：负责协调模型和视图，处理用户操作

这种架构设计使得代码更加模块化，易于维护和扩展。

## 开发特性

- **模块化设计**：项目按功能和职责划分为不同模块，遵循单一职责原则
- **配置管理**：使用ConfigManager统一管理应用配置，支持加载、保存和访问配置值
- **日志系统**：集成全局日志系统，记录应用运行信息，便于调试和错误追踪
- **错误处理**：提供友好的错误提示和异常处理机制
- **资源管理**：集中管理文件资源，统一存储路径

## 许可证

MIT

## 作者

KentWu@AweMinds