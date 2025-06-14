"""
用户模型模块
管理用户账号、密码、权限和有效期
"""
import json
import os
import hashlib
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from ..utils.logger import get_logger

logger = get_logger(__name__)


class TimeValidator:
    """时间验证器 - 防止系统时间篡改"""

    def __init__(self, timestamp_file: str = "data/.timestamp"):
        self.timestamp_file = timestamp_file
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
                return False

            # 验证哈希
            expected_hash = self._generate_hash(timestamp_data['created'])
            if timestamp_data.get('hash') != expected_hash:
                logger.warning("时间戳文件哈希验证失败，可能被篡改")
                return False

            # 检查时间是否倒退（系统时间被修改到过去）
            if current_time < timestamp_data.get('last_check', 0) - 60:  # 允许60秒误差
                logger.warning("检测到系统时间倒退，可能被篡改")
                return False

            # 检查文件时间与系统时间的一致性
            if abs(current_time - file_mtime) > 86400:  # 超过1天差异
                logger.warning("文件时间与系统时间差异过大")
                return False

            # 更新最后检查时间
            timestamp_data['last_check'] = current_time
            self._save_timestamp_data(timestamp_data)

            return True

        except Exception as e:
            logger.error(f"时间验证失败: {e}")
            return False

    def get_secure_now(self) -> datetime:
        """获取安全的当前时间"""
        if not self.is_time_valid():
            # 如果检测到时间篡改，使用文件时间作为参考
            try:
                file_mtime = os.path.getmtime(self.timestamp_file)
                timestamp_data = self._load_timestamp_data()
                if timestamp_data:
                    # 基于文件创建时间和修改时间计算相对安全的时间
                    time_diff = file_mtime - timestamp_data['created']
                    base_time = datetime.fromtimestamp(timestamp_data['created'])
                    return base_time + timedelta(seconds=time_diff)
            except Exception:
                pass

        return datetime.now()


# 全局时间验证器实例
time_validator = TimeValidator()


class User:
    """用户类"""

    def __init__(self, username: str, password: str, role: str = "operator",
                 created_at: str = None, first_login_at: str = None,
                 valid_months: int = 4, is_active: bool = True):
        self.username = username
        self.password_hash = self._hash_password(password) if not password.startswith('$') else password
        self.role = role
        self.created_at = created_at or time_validator.get_secure_now().isoformat()
        self.first_login_at = first_login_at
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
            return False

        # 首先检查系统时间是否被篡改
        if not time_validator.is_time_valid():
            logger.warning(f"用户 {self.username} 验证失败：检测到系统时间可能被篡改")
            return False

        if not self.first_login_at:
            return True  # 还未首次登录，有效

        try:
            first_login = datetime.fromisoformat(self.first_login_at)
            expiry_date = first_login + timedelta(days=self.valid_months * 0)
            current_time = time_validator.get_secure_now()

            is_valid = current_time < expiry_date
            if not is_valid:
                logger.info(
                    f"用户 {self.username} 已过期：首次登录 {self.first_login_at}，当前时间 {current_time.isoformat()}")

            return is_valid
        except Exception as e:
            logger.error(f"验证用户有效期失败: {e}")
            return False

    def set_first_login(self):
        """设置首次登录时间"""
        if not self.first_login_at:
            self.first_login_at = time_validator.get_secure_now().isoformat()

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'username': self.username,
            'password_hash': self.password_hash,
            'role': self.role,
            'created_at': self.created_at,
            'first_login_at': self.first_login_at,
            'valid_months': self.valid_months,
            'is_active': self.is_active
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'User':
        """从字典创建用户对象"""
        user = cls.__new__(cls)
        user.username = data['username']
        user.password_hash = data['password_hash']
        user.role = data.get('role', 'operator')
        user.created_at = data.get('created_at')
        user.first_login_at = data.get('first_login_at')
        user.valid_months = data.get('valid_months', 4)
        user.is_active = data.get('is_active', True)
        return user


class UserManager:
    """用户管理器"""

    def __init__(self, data_file: str = "data/users.json"):
        self.data_file = data_file
        self.integrity_file = data_file + ".integrity"  # 完整性验证文件
        self.users: Dict[str, User] = {}
        self.current_user: Optional[User] = None
        self.is_tampered = False  # 标记是否检测到篡改
        self._ensure_data_dir()
        self._load_users()
        if not self.is_tampered:  # 只有在没有检测到篡改时才初始化默认用户
            self._initialize_default_users()

    def _ensure_data_dir(self):
        """确保数据目录存在"""
        data_dir = os.path.dirname(self.data_file)
        if data_dir and not os.path.exists(data_dir):
            os.makedirs(data_dir)

    def _generate_data_hash(self, data: Dict) -> str:
        """生成用户数据的完整性哈希"""
        # 对关键字段进行哈希，防止篡改
        critical_data = {}
        for username, user_data in data.items():
            critical_data[username] = {
                'username': user_data.get('username'),
                'password_hash': user_data.get('password_hash'),
                'first_login_at': user_data.get('first_login_at'),
                'created_at': user_data.get('created_at'),
                'valid_months': user_data.get('valid_months')
            }

        # 生成确定性的哈希
        data_str = json.dumps(critical_data, sort_keys=True, separators=(',', ':'))
        salt = "pyqt_user_integrity_2024"
        return hashlib.sha256(f"{salt}_{data_str}".encode()).hexdigest()

    def _save_integrity_data(self, data_hash: str, timestamp: float):
        """保存完整性验证数据"""
        try:
            integrity_data = {
                'hash': data_hash,
                'timestamp': timestamp,
                'verification': hashlib.sha256(f"{data_hash}_{timestamp}_verify".encode()).hexdigest()
            }
            with open(self.integrity_file, 'w') as f:
                json.dump(integrity_data, f)
        except Exception as e:
            logger.error(f"保存完整性数据失败: {e}")

    def _load_integrity_data(self) -> Optional[Dict]:
        """加载完整性验证数据"""
        try:
            if os.path.exists(self.integrity_file):
                with open(self.integrity_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"加载完整性数据失败: {e}")
        return None

    def _verify_data_integrity(self, data: Dict) -> bool:
        """验证用户数据完整性"""
        try:
            # 计算当前数据的哈希
            current_hash = self._generate_data_hash(data)

            # 加载保存的完整性数据
            integrity_data = self._load_integrity_data()
            if not integrity_data:
                logger.warning("缺少完整性验证文件")
                return False

            # 验证完整性数据本身的有效性
            expected_verification = hashlib.sha256(
                f"{integrity_data['hash']}_{integrity_data['timestamp']}_verify".encode()
            ).hexdigest()

            if integrity_data.get('verification') != expected_verification:
                logger.error("完整性验证文件被篡改")
                return False

            # 比较哈希值
            if current_hash != integrity_data['hash']:
                logger.error("用户数据文件被篡改，哈希值不匹配")
                return False

            # 检查文件修改时间
            if os.path.exists(self.data_file):
                file_mtime = os.path.getmtime(self.data_file)
                saved_timestamp = integrity_data['timestamp']

                # 如果文件修改时间比保存的时间戳新，说明文件被修改过
                if file_mtime > saved_timestamp + 60:  # 允许60秒误差
                    logger.error(f"用户数据文件在完整性验证后被修改: 文件时间={file_mtime}, 验证时间={saved_timestamp}")
                    return False

            return True

        except Exception as e:
            logger.error(f"验证数据完整性失败: {e}")
            return False

    def _load_users(self):
        """从文件加载用户数据"""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # 验证数据完整性
                if not self._verify_data_integrity(data):
                    logger.error("用户数据完整性验证失败，可能被篡改")
                    self.is_tampered = True  # 标记为已篡改
                    self._handle_integrity_failure()
                    return

                # 加载用户数据
                for username, user_data in data.items():
                    self.users[username] = User.from_dict(user_data)
                logger.info(f"已加载 {len(self.users)} 个用户")
        except Exception as e:
            logger.error(f"加载用户数据失败: {e}")

    def _handle_integrity_failure(self):
        """处理完整性验证失败"""
        logger.critical("检测到用户数据被篡改，系统将拒绝所有登录请求")

        # 备份被篡改的文件作为证据
        if os.path.exists(self.data_file):
            backup_file = f"{self.data_file}.tampered.{int(time.time())}"
            try:
                import shutil
                shutil.copy2(self.data_file, backup_file)
                logger.info(f"已备份被篡改的文件到: {backup_file}")
            except Exception as e:
                logger.error(f"备份文件失败: {e}")

        # 不清空用户数据，保持空状态以拒绝登录

    def _save_users(self):
        """保存用户数据到文件"""
        try:
            data = {username: user.to_dict() for username, user in self.users.items()}

            # 保存用户数据
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            # 生成并保存完整性验证数据
            data_hash = self._generate_data_hash(data)
            current_timestamp = time.time()
            self._save_integrity_data(data_hash, current_timestamp)

            logger.info(f"已保存 {len(self.users)} 个用户数据并更新完整性验证")
        except Exception as e:
            logger.error(f"保存用户数据失败: {e}")

    def _initialize_default_users(self):
        """初始化默认用户"""
        default_users = [
            ('admin', '000000', 'admin'),
            ('operator', '111111', 'operator')
        ]

        for username, password, role in default_users:
            if username not in self.users:
                user = User(username, password, role)
                self.users[username] = user
                logger.info(f"创建默认用户: {username}")

        self._save_users()

    def login(self, username: str, password: str) -> tuple[bool, str]:
        """用户登录"""
        # 首先检查是否检测到篡改
        if self.is_tampered:
            logger.warning(f"拒绝登录请求 - 系统检测到数据篡改: {username}")
            return False, "系统安全异常，请联系管理员"

        # 在登录时再次验证数据完整性
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    current_data = json.load(f)
                if not self._verify_data_integrity(current_data):
                    logger.error("登录时检测到数据被篡改")
                    self.is_tampered = True
                    return False, "系统安全异常，请联系管理员"
            except Exception as e:
                logger.error(f"登录时验证数据完整性失败: {e}")
                return False, "系统异常，请联系管理员"

        if username not in self.users:
            logger.warning(f"登录失败: 用户不存在 - {username}")
            return False, "用户名或密码错误"

        user = self.users[username]

        if not user.verify_password(password):
            logger.warning(f"登录失败: 密码错误 - {username}")
            return False, "用户名或密码错误"

        if not user.is_valid():
            logger.warning(f"登录失败: 用户已失效 - {username}")
            return False, "登录失败，用户已经失效"

        # 设置首次登录时间
        if not user.first_login_at:
            user.set_first_login()
            self._save_users()  # 保存时会自动更新完整性验证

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
        self._save_users()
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
        self._save_users()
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

        self._save_users()
        logger.info(f"管理员 {self.current_user.username} 更新了用户: {username}")
        return True, "用户信息更新成功"
