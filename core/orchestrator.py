import os
import logging
from typing import Dict, Any, List
from datetime import datetime
from pathlib import Path
from core.ai_provider import AIProvider
from config.config_loader import Config

class Orchestrator:
    """
    测试编排引擎：负责读取脚本 -> 调用 AI 解析 -> 分发给执行器
    """
    def __init__(self, ai_provider: AIProvider, runner, test_case_name: str = "test_case"):
        self.ai = ai_provider
        self.runner = runner
        self.test_steps = []
        self.context_store = {} # 变量存储
        self.test_case_name = test_case_name
        self.config = Config()
        
        # 初始化日志
        self._init_logging()
        
        # 初始化截图目录
        self._init_screenshot_dir()
        
        # 获取跳过 AI 的步骤关键词
        self.skip_ai_keywords = self.config.skip_ai_steps
    
    def _init_logging(self):
        """
        初始化日志系统
        """
        if not self.config.logging_enabled:
            self.logger = None
            return
        
        # 确保日志目录存在
        log_file = self.config.logging_file
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        
        # 配置日志
        logging.basicConfig(
            level=getattr(logging, self.config.logging_level),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        
        # 设置 httpx 日志级别为 WARNING，避免显示 HTTP 请求日志
        logging.getLogger('httpx').setLevel(logging.WARNING)
        logging.getLogger('httpcore').setLevel(logging.WARNING)
        
        self.logger = logging.getLogger('AutoFlow')
        self.logger.info(f"AutoFlow initialized. Test case: {self.test_case_name}")
    
    def _init_screenshot_dir(self):
        """
        初始化截图目录，并清空旧截图
        """
        if not self.config.screenshot_enabled:
            self.screenshot_dir = None
            return
        
        # 创建 temp_screenshots/test_case_name 目录
        base_path = self.config.screenshot_save_path
        self.screenshot_dir = os.path.join(base_path, self.test_case_name)
        
        # 如果目录已存在，清空其中的所有文件
        if os.path.exists(self.screenshot_dir):
            import shutil
            for filename in os.listdir(self.screenshot_dir):
                file_path = os.path.join(self.screenshot_dir, filename)
                try:
                    if os.path.isfile(file_path):
                        os.unlink(file_path)
                    elif os.path.isdir(file_path):
                        shutil.rmtree(file_path)
                except Exception as e:
                    self.logger.warning(f"Failed to delete {file_path}: {e}")
            self.logger.info(f"Cleared old screenshots in: {self.screenshot_dir}")
        
        # 创建目录（如果不存在）
        os.makedirs(self.screenshot_dir, exist_ok=True)
        
        self.logger.info(f"Screenshot directory: {self.screenshot_dir}")
    
    def _take_screenshot(self, step_name: str, status: str = "normal") -> str:
        """
        拍摄截图并保存到指定目录
        
        Args:
            step_name: 步骤名称
            status: 状态 (normal, success, fail)
        
        Returns:
            截图文件路径
        """
        if not self.config.screenshot_enabled or not self.screenshot_dir:
            return None
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{step_name}_{status}_{timestamp}.png"
        filepath = os.path.join(self.screenshot_dir, filename)
        
        try:
            self.runner.page.screenshot(path=filepath)
            self.logger.info(f"Screenshot saved: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"Failed to take screenshot: {e}")
            return None
    
    def _log_step(self, step: str, intent: Dict, result: str, error: str = None):
        """
        记录步骤执行日志
        """
        if not self.logger:
            return
        
        log_data = {
            "step": step,
            "intent": intent,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }
        
        if error:
            log_data["error"] = error
        
        if result == "pass":
            self.logger.info(f"Step passed: {step}")
        else:
            self.logger.error(f"Step failed: {step} - {error}")
    
    def load_script(self, script_content: str):
        lines = script_content.split('\n')
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#'):
                self.test_steps.append(line)
        
        self.logger.info(f"Loaded {len(self.test_steps)} test steps")
    
    def _replace_variables(self, text: str) -> str:
        """
        替换文本中的变量，格式为 ${var_name}
        """
        for key, value in self.context_store.items():
            text = text.replace(f"${{{key}}}", str(value))
        return text

    def _clean_url(self, url: str) -> str:
        """
        清理 URL，移除反引号、引号和多余空格
        """
        if not url:
            return url
        # 移除反引号、引号和前后空格
        url = url.strip().strip('`').strip('"').strip("'")
        return url
    
    def _should_skip_ai(self, step: str) -> bool:
        """
        判断是否应该跳过 AI 解析
        
        Args:
            step: 测试步骤
        
        Returns:
            True 表示应该跳过 AI
        """
        step_lower = step.lower()
        for keyword in self.skip_ai_keywords:
            if keyword in step_lower:
                return True
        return False
    
    def _extract_url_from_step(self, step: str) -> str:
        """
        从步骤中提取 URL
        
        Args:
            step: 测试步骤，如 "open https://example.com"
        
        Returns:
            提取的 URL
        """
        # 尝试匹配常见的 URL 模式
        import re
        
        # 匹配 http:// 或 https:// 开头的 URL
        url_pattern = r'https?://[^\s]+'
        match = re.search(url_pattern, step)
        
        if match:
            return match.group(0)
        
        # 如果没有找到 URL，尝试提取引号内的内容
        quote_pattern = r'["\']([^"\']+)["\']'
        match = re.search(quote_pattern, step)
        
        if match:
            return match.group(1)
        
        return None
    
    def run(self):
        print(f"🚀 Starting Test Execution ({len(self.test_steps)} steps)...")
        if self.logger:
            self.logger.info(f"Starting test execution with {len(self.test_steps)} steps")
        
        results = []
        
        for i, step in enumerate(self.test_steps):
            # 0. 变量替换
            step = self._replace_variables(step)
            print(f"\n[Step {i+1}] {step}")
            
            # 检查是否应该跳过 AI
            skip_ai = self._should_skip_ai(step)
            intent = None
            
            if skip_ai:
                # 直接解析并执行，不调用 AI
                print(f"   ⚡ Skipping AI (direct execution)")
                url = self._extract_url_from_step(step)
                if url:
                    url = self._clean_url(url)
                    intent = {
                        "type": "navigation",
                        "url": url,
                        "skip_ai": True
                    }
                    print(f"   🎯 Extracted URL: {url}")
                else:
                    print(f"   ⚠️ Could not extract URL from step: {step}")
            else:
                # 等待页面稳定和 modal 出现，确保获取最新的 DOM
                print(f"   ⏳ Waiting for page to stabilize and modal to appear...")
                self.runner.wait_for_stable()
                self.runner.wait_for_modal()
                
                # 获取当前上下文（截图/DOM）
                context = self.runner.get_context()
                print(f"   📄 Got context: URL={context['url'][:50]}..., DOM length={len(context['dom_snippet'])}")
                
                # AI 解析意图
                intent = self.ai.analyze_intent(step, context)
                print(f"   🧠 AI Intent: {intent}")
            
            # 执行
            try:
                if intent["type"] == "navigation":
                    # 兼容不同的字段名：url 或 value
                    url = intent.get("url") or intent.get("value")
                    if url:
                        url = self._clean_url(url)
                        self.runner.goto(url)
                        
                        # 执行成功后截图
                        self._take_screenshot(f"step_{i+1}", "success")
                    else:
                        raise Exception("No URL found in navigation intent")
                elif intent["type"] == "interaction":
                    # 将原始指令传递给 runner，用于上下文判断
                    intent["raw_instruction"] = step
                    self.runner.execute_action(intent)
                    
                    # 执行成功后截图
                    self._take_screenshot(f"step_{i+1}", "success")
                elif intent["type"] == "variable_storage":
                    # 处理变量保存逻辑
                    key = intent.get("key")
                    value = intent.get("value")
                    self.context_store[key] = value
                    print(f"   💾 Stored variable: {key} = {value}")
                    
                    # 执行成功后截图
                    self._take_screenshot(f"step_{i+1}", "success")
                
                # 记录成功日志
                self._log_step(step, intent, "pass")
                results.append({"step": step, "status": "pass"})
            except Exception as e:
                print(f"   ❌ Error: {str(e)}")
                
                # 失败截图
                screenshot_path = self._take_screenshot(f"step_{i+1}", "fail")
                
                # 记录失败日志
                self._log_step(step, intent, "fail", str(e))
                
                results.append({
                    "step": step, 
                    "status": "fail", 
                    "error": str(e),
                    "screenshot": screenshot_path
                })
                break # 失败即停止
        
        # 测试完成后的总结日志
        if self.logger:
            passed = sum(1 for r in results if r["status"] == "pass")
            failed = sum(1 for r in results if r["status"] == "fail")
            self.logger.info(f"Test execution completed. Passed: {passed}, Failed: {failed}")
        
        return results
