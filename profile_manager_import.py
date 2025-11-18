"""
Profile Manager для импорта
Менеджер профилей для импорта данных с шифрованием
"""

import json
import os
import base64
import logging
from datetime import datetime
from typing import List, Dict, Optional
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)


class ProfileManagerImport:
    """Менеджер для сохранения и загрузки профилей импорта"""
    
    def __init__(self, profiles_file: str = "profiles_import.encrypted", key_file: str = ".key_import"):
        """
        Инициализация менеджера профилей импорта
        
        Args:
            profiles_file: Файл для хранения зашифрованных профилей импорта
            key_file: Файл для хранения ключа шифрования
        """
        self.profiles_file = profiles_file
        self.key_file = key_file
        self._key = self._load_or_generate_key()
        self.fernet = Fernet(self._key)
        self.profiles: List[Dict] = self._load_profiles()
    
    def _load_or_generate_key(self) -> bytes:
        """Загрузка или генерация ключа шифрования"""
        if os.path.exists(self.key_file):
            with open(self.key_file, "rb") as f:
                key = f.read()
        else:
            key = Fernet.generate_key()
            with open(self.key_file, "wb") as f:
                f.write(key)
            logger.info(f"Сгенерирован новый ключ шифрования для импорта: {self.key_file}")
        return key
    
    def _encrypt_token(self, token: str) -> str:
        """Шифрование токена"""
        return self.fernet.encrypt(token.encode()).decode()
    
    def _decrypt_token(self, encrypted_token: str) -> str:
        """Дешифрование токена"""
        return self.fernet.decrypt(encrypted_token.encode()).decode()
    
    def _load_profiles(self) -> List[Dict]:
        """Загрузка профилей из файла"""
        if not os.path.exists(self.profiles_file):
            return []
        
        try:
            with open(self.profiles_file, "rb") as f:
                encrypted_data = f.read()
            
            if not encrypted_data:
                return []
            
            decrypted_data = self.fernet.decrypt(encrypted_data)
            profiles = json.loads(decrypted_data.decode())
            
            logger.info(f"Загружено {len(profiles)} профилей импорта")
            return profiles
        
        except Exception as e:
            logger.error(f"Ошибка загрузки профилей импорта: {e}")
            return []
    
    def _save_profiles(self):
        """Сохранение профилей в файл"""
        try:
            profiles_json = json.dumps(self.profiles, ensure_ascii=False, indent=2)
            encrypted_data = self.fernet.encrypt(profiles_json.encode())
            
            with open(self.profiles_file, "wb") as f:
                f.write(encrypted_data)
            
            logger.info(f"Сохранено {len(self.profiles)} профилей импорта")
        
        except Exception as e:
            logger.error(f"Ошибка сохранения профилей импорта: {e}")
            raise
    
    def save_profile(self, domain: str, token: str, profile_name: Optional[str] = None) -> Dict:
        """Сохранение или обновление профиля импорта"""
        domain = domain.strip()
        token = token.strip()
        
        # Ищем существующий профиль
        existing_profile = None
        for profile in self.profiles:
            if profile["domain"] == domain:
                existing_profile = profile
                break
        
        # Генерируем имя профиля если не указано
        if not profile_name:
            profile_name = f"{domain} - Import"
        
        # Создаем или обновляем профиль
        if existing_profile:
            existing_profile["token"] = self._encrypt_token(token)
            existing_profile["name"] = profile_name
            existing_profile["last_used"] = datetime.now().isoformat()
            profile = existing_profile
            logger.info(f"Обновлен профиль импорта: {profile_name}")
        else:
            profile = {
                "domain": domain,
                "token": self._encrypt_token(token),
                "name": profile_name,
                "created": datetime.now().isoformat(),
                "last_used": datetime.now().isoformat()
            }
            self.profiles.append(profile)
            logger.info(f"Создан новый профиль импорта: {profile_name}")
        
        self._save_profiles()
        return profile
    
    def get_profile_names(self) -> List[str]:
        """Получение списка имен профилей"""
        # Сортируем по времени последнего использования
        sorted_profiles = sorted(
            self.profiles,
            key=lambda x: x.get("last_used", ""),
            reverse=True
        )
        return [p["name"] for p in sorted_profiles]
    
    def get_profile_by_index(self, index: int) -> Optional[Dict]:
        """Получение профиля по индексу"""
        names = self.get_profile_names()
        if 0 <= index < len(names):
            name = names[index]
            for profile in self.profiles:
                if profile["name"] == name:
                    # Возвращаем копию с расшифрованным токеном
                    profile_copy = profile.copy()
                    profile_copy["token"] = self._decrypt_token(profile["token"])
                    return profile_copy
        return None
    
    def update_last_used(self, domain: str):
        """Обновление времени последнего использования"""
        for profile in self.profiles:
            if profile["domain"] == domain:
                profile["last_used"] = datetime.now().isoformat()
                self._save_profiles()
                break
    
    def delete_profile(self, domain: str) -> bool:
        """Удаление профиля"""
        initial_count = len(self.profiles)
        self.profiles = [p for p in self.profiles if p["domain"] != domain]
        
        if len(self.profiles) < initial_count:
            self._save_profiles()
            logger.info(f"Удален профиль импорта для домена: {domain}")
            return True
        
        return False

