"""
用户模型模块
管理用户账号、密码、权限和有效期
"""
import hashlib
import json
import os
import time
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from ..utils.logger import get_logger
from ..utils.resource_manager import get_resource_path

logger = get_logger(__name__)


class TimeValidator:
    """时间验证器 - 防止系统时间篡改"""

    def __init__(self, timestamp_file: str = ".timestamp"):
        self.timestamp_file = get_resource_path(timestamp_file)
        self._ensure_timestamp_file()

    def _ensure_timestamp_file(self):
        """确保时间戳文件存在"""
        if not os.path.exists(self.timestamp_file):
            self._create_timestamp_file()

    def _create_timestamp_file(self):
        """创建时间戳文件"""
        try:
            os.makedirs(os.path.dirname(self.timestamp_file), exist_ok=True)
            current_time = time.time()
            # 创建加密的时间戳记录
            timestamp_data = {
                'created': current_time,
                'last_check': current_time,
                'hash': self._generate_hash(current_time)
            }
            with open(self.timestamp_file, 'w') as f:
                json.dump(timestamp_data, f)
        except Exception as e:
            logger.error(f"创建时间戳文件失败: {e}")

    def _generate_hash(self, timestamp: float) -> str:
        """生成时间戳哈希"""
        # 使用文件路径和时间戳生成哈希，增加篡改难度
        data = f"{self.timestamp_file}_{timestamp}_pyqt_security"
        return hashlib.sha256(data.encode()).hexdigest()

    def _load_timestamp_data(self) -> Optional[Dict]:
        """加载时间戳数据"""
        try:
            if os.path.exists(self.timestamp_file):
                with open(self.timestamp_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"加载时间戳数据失败: {e}")
        return None

    def _save_timestamp_data(self, data: Dict):
        """保存时间戳数据"""
        try:
            with open(self.timestamp_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            logger.error(f"保存时间戳数据失败: {e}")

    def is_time_valid(self) -> bool:
        """检查系统时间是否有效（未被篡改）"""
        try:
            # 获取文件的修改时间
            file_mtime = os.path.getmtime(self.timestamp_file)
            current_time = time.time()

            # 加载时间戳数据
            timestamp_data = self._load_timestamp_data()
            if not timestamp_data:
                sys.exit(0)  # 直接退出

            # 验证哈希
            expected_hash = self._generate_hash(timestamp_data['created'])
            if timestamp_data.get('hash') != expected_hash:
                logger.warning("时间戳文件哈希验证失败，可能被篡改")
                sys.exit(0)  # 直接退出

            # 检查时间是否倒退（系统时间被修改到过去）
            if current_time < timestamp_data.get('last_check', 0) - 60:  # 允许60秒误差
                logger.warning("检测到系统时间倒退，可能被篡改")
                sys.exit(0)  # 直接退出

            # 检查文件时间与系统时间的一致性
            if abs(current_time - file_mtime) > 86400:  # 超过1天差异
                logger.warning("文件时间与系统时间差异过大")
                sys.exit(0)  # 直接退出

            # 更新最后检查时间
            timestamp_data['last_check'] = current_time
            self._save_timestamp_data(timestamp_data)

            return True

        except Exception as e:
            logger.error(f"时间验证失败: {e}")
            sys.exit(0)  # 直接退出

    def get_secure_now(self) -> datetime:
        """获取安全的当前时间"""
        if not self.is_time_valid():
            sys.exit(0)  # 直接退出
        return datetime.now()


# 全局时间验证器实例
time_validator = TimeValidator()


class User:
    """用户类"""
    
    # 固定的初始化时间
    INITIALIZATION_TIME = "2025-02-15T00:00:00.0"
    
    def __init__(self, username: str, password: str, role: str = "operator", 
                 created_at: str = None, valid_months: int = 4, is_active: bool = True):
        self.username = username
        self.password_hash = self._hash_password(password) if not password.startswith('$') else password
        self.role = role
        self.created_at = created_at or time_validator.get_secure_now().isoformat()
        self.valid_months = valid_months
        self.is_active = is_active
    
    def _hash_password(self, password: str) -> str:
        """对密码进行哈希处理"""
        return hashlib.sha256(f"pyqt_app_{password}".encode()).hexdigest()
    
    def verify_password(self, password: str) -> bool:
        """验证密码"""
        return self.password_hash == self._hash_password(password)
    
    def is_valid(self) -> bool:
        """检查用户是否有效（未过期且激活）"""
        if not self.is_active:
            sys.exit(0)  # 用户未激活，直接退出
        
        # 首先检查系统时间是否被篡改
        if not time_validator.is_time_valid():
            sys.exit(0)  # 时间验证失败，直接退出
        
        try:
            # 使用固定的初始化时间进行有效期计算
            initialization_time = datetime.fromisoformat(self.INITIALIZATION_TIME)
            expiry_date = initialization_time + timedelta(days=self.valid_months * 30)
            current_time = time_validator.get_secure_now()
            
            is_valid = current_time < expiry_date
            if not is_valid:
                logger.info(
                    f"用户 {self.username} 已过期：初始化时间 {self.INITIALIZATION_TIME}，当前时间 {current_time.isoformat()}")
                sys.exit(0)  # 用户已过期，直接退出
            
            return is_valid
        except Exception as e:
            logger.error(f"验证用户有效期失败: {e}")
            sys.exit(0)  # 验证失败，直接退出


class UserManager:
    """用户管理器"""

    def __init__(self):
        self.users: Dict[str, User] = {}
        self.current_user: Optional[User] = None
        self._initialize_users()

    def _initialize_users(self):
        """初始化用户 - 直接在代码中定义"""
        # 直接在代码中定义用户信息，无法被外部修改
        user_definitions = [
            {
                'username': 'admin',
                'password': '000000',
                'role': 'admin',
                'valid_months': 4,
                'is_active': True
            },
            {
                'username': 'operator',
                'password': '111111', 
                'role': 'operator',
                'valid_months': 4,
                'is_active': True
            }
        ]
        
        for user_def in user_definitions:
            user = User(
                username=user_def['username'],
                password=user_def['password'],
                role=user_def['role'],
                valid_months=user_def['valid_months'],
                is_active=user_def['is_active']
            )
            self.users[user_def['username']] = user
            logger.info(f"初始化用户: {user_def['username']}")

    def login(self, username: str, password: str) -> tuple[bool, str]:
        """用户登录"""
        if username not in self.users:
            logger.warning(f"登录失败: 用户不存在 - {username}")
            return False, "用户名或密码错误"
        
        user = self.users[username]
        
        if not user.verify_password(password):
            logger.warning(f"登录失败: 密码错误 - {username}")
            return False, "用户名或密码错误"
        
        if not user.is_valid():
            sys.exit(0)  # 用户无效，直接退出
        
        self.current_user = user
        logger.info(f"用户登录成功: {username}")
        return True, "登录成功"

    def logout(self):
        """用户登出"""
        if self.current_user:
            logger.info(f"用户登出: {self.current_user.username}")
            self.current_user = None

    def is_logged_in(self) -> bool:
        """检查是否已登录"""
        return self.current_user is not None

    def get_current_user(self) -> Optional[User]:
        """获取当前登录用户"""
        return self.current_user

    def is_admin(self) -> bool:
        """检查当前用户是否为管理员"""
        return self.current_user and self.current_user.role == 'admin'

    def get_all_users(self) -> List[User]:
        """获取所有用户（已登录用户可用）"""
        if not self.is_logged_in():
            return []
        return list(self.users.values())

    def add_user(self, username: str, password: str, role: str = "operator",
                 valid_months: int = 4) -> tuple[bool, str]:
        """添加用户（仅管理员可用）"""
        if not self.is_admin():
            return False, "权限不足"

        if username in self.users:
            return False, "用户名已存在"

        user = User(username, password, role, valid_months=valid_months)
        self.users[username] = user
        logger.info(f"管理员 {self.current_user.username} 添加了用户: {username}")
        return True, "用户添加成功"

    def delete_user(self, username: str) -> tuple[bool, str]:
        """删除用户（仅管理员可用）"""
        if not self.is_admin():
            return False, "权限不足"

        if username not in self.users:
            return False, "用户不存在"

        if username == self.current_user.username:
            return False, "不能删除当前登录用户"

        del self.users[username]
        logger.info(f"管理员 {self.current_user.username} 删除了用户: {username}")
        return True, "用户删除成功"

    def update_user(self, username: str, **kwargs) -> tuple[bool, str]:
        """更新用户信息（仅管理员可用）"""
        if not self.is_admin():
            return False, "权限不足"

        if username not in self.users:
            return False, "用户不存在"

        user = self.users[username]

        if 'password' in kwargs:
            user.password_hash = user._hash_password(kwargs['password'])
        if 'role' in kwargs:
            user.role = kwargs['role']
        if 'is_active' in kwargs:
            user.is_active = kwargs['is_active']
        if 'valid_months' in kwargs:
            user.valid_months = kwargs['valid_months']

        logger.info(f"管理员 {self.current_user.username} 更新了用户: {username}")
        return True, "用户信息更新成功"
