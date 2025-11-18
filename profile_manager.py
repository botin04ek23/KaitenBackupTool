"""
Profile Manager
Менеджер профилей пользователей с шифрованием
"""

import json
import os
import base64
import logging
from datetime import datetime
from typing import List, Dict, Optional
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)


class ProfileManager:
    """Менеджер для сохранения и загрузки профилей пользователей"""
    
    def __init__(self, profiles_file: str = "profiles.encrypted", key_file: str = ".key"):
        """
        Инициализация менеджера профилей
        
        Args:
            profiles_file: Файл для хранения зашифрованных профилей
            key_file: Файл для хранения ключа шифрования
        """
        self.profiles_file = profiles_file
        self.key_file = key_file
        self.cipher_suite = self._get_cipher_suite()
        
    def _get_cipher_suite(self) -> Fernet:
        """
        Получение или создание ключа шифрования
        
        Returns:
            Fernet cipher suite для шифрования/дешифрования
        """
        # Генерируем ключ на основе системной информации
        # Это не идеально, но достаточно для базовой защиты
        if os.path.exists(self.key_file):
            try:
                with open(self.key_file, 'rb') as f:
                    key = f.read()
                return Fernet(key)
            except Exception as e:
                logger.warning(f"Ошибка чтения ключа: {e}. Создаю новый ключ.")
        
        # Создаем новый ключ
        key = Fernet.generate_key()
        try:
            with open(self.key_file, 'wb') as f:
                f.write(key)
            # Делаем файл скрытым и доступным только пользователю (если возможно)
            if os.name == 'nt':  # Windows
                import stat
                os.chmod(self.key_file, stat.S_IREAD | stat.S_IWRITE)
        except Exception as e:
            logger.warning(f"Не удалось сохранить ключ: {e}")
        
        return Fernet(key)
    
    def _encrypt_token(self, token: str) -> str:
        """
        Шифрование токена
        
        Args:
            token: API токен
            
        Returns:
            Зашифрованный токен (base64)
        """
        if not token:
            return ""
        try:
            encrypted = self.cipher_suite.encrypt(token.encode())
            return base64.b64encode(encrypted).decode()
        except Exception as e:
            logger.error(f"Ошибка шифрования токена: {e}")
            return ""
    
    def _decrypt_token(self, encrypted_token: str) -> str:
        """
        Дешифрование токена
        
        Args:
            encrypted_token: Зашифрованный токен (base64)
            
        Returns:
            Расшифрованный токен
        """
        if not encrypted_token:
            return ""
        try:
            encrypted = base64.b64decode(encrypted_token.encode())
            decrypted = self.cipher_suite.decrypt(encrypted)
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Ошибка дешифрования токена: {e}")
            return ""
    
    def save_profile(self, domain: str, space_id: str, token: str, profile_name: Optional[str] = None) -> Dict:
        """
        Сохранение профиля пользователя
        
        Args:
            domain: Домен Kaiten
            space_id: ID пространства
            token: API токен (будет зашифрован)
            profile_name: Имя профиля (опционально)
            
        Returns:
            Сохраненный профиль
        """
        profiles = self.load_all_profiles()
        
        # Создаем имя профиля, если не указано
        if not profile_name:
            profile_name = f"{domain} - Space {space_id}"
        
        # Шифруем токен
        encrypted_token = self._encrypt_token(token)
        
        # Создаем или обновляем профиль
        profile = {
            "name": profile_name,
            "domain": domain,
            "space_id": space_id,
            "token_encrypted": encrypted_token,
            "created_at": datetime.now().isoformat(),
            "last_used": datetime.now().isoformat()
        }
        
        # Проверяем, существует ли профиль с таким доменом и space_id
        existing_index = None
        for i, p in enumerate(profiles):
            if p.get("domain") == domain and p.get("space_id") == space_id:
                existing_index = i
                # Обновляем существующий профиль
                profile["created_at"] = p.get("created_at", datetime.now().isoformat())
                break
        
        if existing_index is not None:
            profiles[existing_index] = profile
        else:
            profiles.append(profile)
        
        # Сортируем по дате последнего использования (сначала новые)
        profiles.sort(key=lambda x: x.get("last_used", ""), reverse=True)
        
        # Сохраняем профили
        self._save_profiles(profiles)
        
        logger.info(f"Профиль сохранен: {profile_name}")
        return profile
    
    def load_all_profiles(self) -> List[Dict]:
        """
        Загрузка всех профилей
        
        Returns:
            Список профилей (токены остаются зашифрованными)
        """
        if not os.path.exists(self.profiles_file):
            return []
        
        try:
            with open(self.profiles_file, 'r', encoding='utf-8') as f:
                encrypted_data = f.read()
            
            if not encrypted_data:
                return []
            
            # Дешифруем данные
            encrypted_bytes = base64.b64decode(encrypted_data.encode())
            decrypted_data = self.cipher_suite.decrypt(encrypted_bytes)
            profiles = json.loads(decrypted_data.decode())
            
            return profiles if isinstance(profiles, list) else []
            
        except Exception as e:
            logger.error(f"Ошибка загрузки профилей: {e}")
            return []
    
    def get_profile(self, domain: str, space_id: str) -> Optional[Dict]:
        """
        Получение конкретного профиля с расшифрованным токеном
        
        Args:
            domain: Домен Kaiten
            space_id: ID пространства
            
        Returns:
            Профиль с расшифрованным токеном или None
        """
        profiles = self.load_all_profiles()
        
        for profile in profiles:
            if profile.get("domain") == domain and profile.get("space_id") == space_id:
                # Расшифровываем токен для использования
                decrypted_profile = profile.copy()
                decrypted_profile["token"] = self._decrypt_token(profile.get("token_encrypted", ""))
                return decrypted_profile
        
        return None
    
    def get_profile_by_index(self, index: int) -> Optional[Dict]:
        """
        Получение профиля по индексу с расшифрованным токеном
        
        Args:
            index: Индекс профиля в списке
            
        Returns:
            Профиль с расшифрованным токеном или None
        """
        profiles = self.load_all_profiles()
        
        if 0 <= index < len(profiles):
            profile = profiles[index]
            decrypted_profile = profile.copy()
            decrypted_profile["token"] = self._decrypt_token(profile.get("token_encrypted", ""))
            return decrypted_profile
        
        return None
    
    def update_last_used(self, domain: str, space_id: str):
        """
        Обновление времени последнего использования профиля
        
        Args:
            domain: Домен Kaiten
            space_id: ID пространства
        """
        profiles = self.load_all_profiles()
        
        for profile in profiles:
            if profile.get("domain") == domain and profile.get("space_id") == space_id:
                profile["last_used"] = datetime.now().isoformat()
                break
        
        # Сортируем по дате последнего использования
        profiles.sort(key=lambda x: x.get("last_used", ""), reverse=True)
        
        self._save_profiles(profiles)
    
    def delete_profile(self, domain: str, space_id: str) -> bool:
        """
        Удаление профиля
        
        Args:
            domain: Домен Kaiten
            space_id: ID пространства
            
        Returns:
            True если профиль удален, False если не найден
        """
        profiles = self.load_all_profiles()
        
        original_length = len(profiles)
        profiles = [p for p in profiles if not (p.get("domain") == domain and p.get("space_id") == space_id)]
        
        if len(profiles) < original_length:
            self._save_profiles(profiles)
            logger.info(f"Профиль удален: {domain} - Space {space_id}")
            return True
        
        return False
    
    def _save_profiles(self, profiles: List[Dict]):
        """
        Сохранение профилей в зашифрованном виде
        
        Args:
            profiles: Список профилей (токены должны быть уже зашифрованы)
        """
        try:
            # Конвертируем в JSON
            json_data = json.dumps(profiles, ensure_ascii=False, indent=2)
            
            # Шифруем данные
            encrypted = self.cipher_suite.encrypt(json_data.encode())
            encrypted_b64 = base64.b64encode(encrypted).decode()
            
            # Сохраняем
            with open(self.profiles_file, 'w', encoding='utf-8') as f:
                f.write(encrypted_b64)
            
            logger.debug(f"Сохранено профилей: {len(profiles)}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения профилей: {e}")
    
    def get_profile_names(self) -> List[str]:
        """
        Получение списка имен профилей для отображения в UI
        
        Returns:
            Список строк с информацией о профилях
        """
        profiles = self.load_all_profiles()
        names = []
        
        for profile in profiles:
            name = profile.get("name", "Unknown")
            domain = profile.get("domain", "")
            space_id = profile.get("space_id", "")
            last_used = profile.get("last_used", "")
            
            # Форматируем дату
            try:
                if last_used:
                    dt = datetime.fromisoformat(last_used)
                    date_str = dt.strftime("%d.%m.%Y %H:%M")
                else:
                    date_str = "Никогда"
            except:
                date_str = "Неизвестно"
            
            display_name = f"{name} ({domain} - {space_id}) - {date_str}"
            names.append(display_name)
        
        return names

