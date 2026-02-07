import json
import os
from pathlib import Path

class Config:
    _instance = None
    _config = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def load(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "config.json")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self._config = json.load(f)
        return self._config
    
    def get(self, key_path, default=None):
        if self._config is None:
            self.load()
        
        keys = key_path.split('.')
        value = self._config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    @property
    def ai_provider(self):
        return self.get('ai.provider', 'deepseek')
    
    @property
    def ai_model(self):
        return self.get('ai.model', 'deepseek-chat')
    
    @property
    def ai_api_key_env(self):
        return self.get('ai.api_key_env', 'DEEPSEEK_API_KEY')
    
    @property
    def ai_base_url(self):
        return self.get('ai.base_url', 'https://api.deepseek.com')
    
    @property
    def browser_headless(self):
        return self.get('browser.headless', False)
    
    @property
    def browser_slow_mo(self):
        return self.get('browser.slow_mo', 1000)
    
    @property
    def browser_viewport(self):
        return self.get('browser.viewport', {'width': 1280, 'height': 720})
    
    @property
    def timeout_navigation(self):
        return self.get('browser.timeout.navigation', 30000)
    
    @property
    def timeout_action(self):
        return self.get('browser.timeout.action', 5000)
    
    @property
    def timeout_modal(self):
        return self.get('browser.timeout.modal', 5000)
    
    @property
    def screenshot_enabled(self):
        return self.get('screenshot.enabled', True)
    
    @property
    def screenshot_save_path(self):
        return self.get('screenshot.save_path', 'temp_screenshots')
    
    @property
    def logging_enabled(self):
        return self.get('logging.enabled', True)
    
    @property
    def logging_file(self):
        return self.get('logging.file', 'logs/autoflow.log')
    
    @property
    def logging_level(self):
        return self.get('logging.level', 'INFO')
    
    @property
    def skip_ai_steps(self):
        return self.get('test_case.skip_ai_steps', ['open', 'navigate', 'goto'])
