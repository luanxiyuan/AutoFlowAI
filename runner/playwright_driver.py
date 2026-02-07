import time
import os
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

class RealPlaywrightRunner:
    """
    真实的 Playwright 执行器
    """
    def __init__(self, headless=False):
        self.playwright = sync_playwright().start()
        # 启动浏览器，headless=False 表示显示浏览器界面
        self.browser = self.playwright.chromium.launch(headless=headless, slow_mo=1000)
        self.context = self.browser.new_context(
            viewport={'width': 1280, 'height': 720}
        )
        self.page = self.context.new_page()
        print("   [Runner] 🌍 Real Browser initialized (Headless=False).")

    def _clean_dom_with_bs4(self, html_content: str) -> str:
        """
        使用 BeautifulSoup 清洗 DOM
        
        Args:
            html_content: 原始 HTML 内容
        
        Returns:
            清洗后的 HTML 内容
        """
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # 移除干扰元素
        for tag in soup.find_all(['script', 'style', 'svg', 'link', 'meta', 'noscript', 'iframe', 'frame']):
            tag.decompose()
        
        # 移除注释
        for comment in soup.find_all(string=lambda text: isinstance(text, type(soup.find(string=True))) and text.strip().startswith('<!--')):
            comment.extract()
        
        # 保留关键属性，移除其他属性
        keep_attrs = {'id', 'name', 'class', 'role', 'aria-label', 'placeholder', 'type', 'value', 'href', 'src', 'alt', 'title', 'data-testid', 'data-cy', 'data-qa'}
        
        for tag in soup.find_all(True):
            # 保留所有属性，但只保留关键属性
            attrs_to_remove = []
            for attr in tag.attrs:
                if attr.lower() not in keep_attrs:
                    attrs_to_remove.append(attr)
            
            for attr in attrs_to_remove:
                del tag[attr]
        
        # 格式化输出，使其更易读
        cleaned_html = soup.prettify()
        
        return cleaned_html

    def get_context(self):
        # 获取原始 HTML
        raw_html = self.page.content()
        
        # 使用 BeautifulSoup 清洗 DOM
        cleaned_html = self._clean_dom_with_bs4(raw_html)
        
        return {
            "url": self.page.url,
            "dom_snippet": cleaned_html  # 不限制长度，确保包含所有 DOM 元素
        }

    def wait_for_stable(self):
        """
        Wait for the page to be stable (load, network idle).
        """
        try:
            self.page.wait_for_load_state("load", timeout=5000)
            self.page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            # Ignore timeouts if page is already idle or keeps polling
            pass

    def wait_for_modal(self, timeout=5000):
        """
        等待 modal/popup 出现
        """
        try:
            # 等待常见的 modal 选择器出现
            modal_selectors = [
                '[role="dialog"]',
                '[role="modal"]',
                '.modal',
                '.dialog',
                '.popup',
                '[aria-modal="true"]'
            ]
            
            for selector in modal_selectors:
                try:
                    self.page.wait_for_selector(selector, timeout=timeout // len(modal_selectors))
                    print(f"   [Runner] 🪟 Modal detected with selector: {selector}")
                    return True
                except Exception:
                    continue
            
            return False
        except Exception as e:
            print(f"   [Runner] ⚠️ Error waiting for modal: {e}")
            return False

    def goto(self, url):
        print(f"   [Runner] Navigating to: {url}")
        self.page.goto(url)
        self.wait_for_stable()

    def execute_action(self, intent):
        action = intent.get("action")
        
        if action == "click":
            # AI 返回的选择器数组（按优先级排序）
            ai_selectors = intent.get("selectors", [])
            target_text = intent.get("target_text")
            
            # 检查 instruction 是否包含 modal/popup 关键词
            instruction_lower = str(intent.get("raw_instruction", "")).lower()
            force_modal = any(keyword in instruction_lower for keyword in ["popup", "modal", "dialog", "window", "overlay"])
            
            print(f"   [Runner] 🎯 Force modal priority: {force_modal}")
            
            # 1. 优先尝试 AI 返回的选择器数组
            if ai_selectors:
                print(f"   [Runner] 🤖 AI returned {len(ai_selectors)} selectors (priority order):")
                for i, selector in enumerate(ai_selectors, 1):
                    print(f"      {i}. {selector}")
                
                for selector in ai_selectors:
                    try:
                        self.page.locator(selector).first.click(timeout=5000)
                        print(f"   [Runner] ✅ Successfully clicked using selector: {selector}")
                        self.wait_for_modal()
                        self.wait_for_stable()
                        return # 成功则返回
                    except Exception as e:
                        print(f"   [Runner] ⚠️ Selector failed: {e}")
                        continue
            
            # 2. 如果 AI 选择器都失败，使用文本匹配
            if target_text:
                print(f"   [Runner] 🔎 Fallback: Searching for elements with text: '{target_text}'")
                
                # 获取所有包含目标文本的元素
                all_elements = self.page.get_by_text(target_text, exact=False).all()
                
                print(f"   [Runner] 📊 Found {len(all_elements)} matching elements")
                
                # 分类：modal 元素 vs 非 modal 元素
                modal_elements = []
                non_modal_elements = []
                
                for i, element in enumerate(all_elements):
                    try:
                        # 检查元素是否在 modal 中
                        is_in_modal = element.evaluate("""el => {
                            let parent = el;
                            while (parent) {
                                if (parent.getAttribute('role') === 'dialog' || 
                                    parent.getAttribute('role') === 'modal' ||
                                    parent.getAttribute('aria-modal') === 'true' ||
                                    parent.classList.contains('modal') ||
                                    parent.classList.contains('dialog') ||
                                    parent.classList.contains('popup')) {
                                    return true;
                                }
                                parent = parent.parentElement;
                            }
                            return false;
                        }""")
                        
                        if is_in_modal:
                            modal_elements.append((i, element, True))
                        else:
                            non_modal_elements.append((i, element, False))
                    except Exception:
                        non_modal_elements.append((i, element, False))
                
                # 优先尝试 modal 中的元素
                elements_to_try = modal_elements + non_modal_elements
                
                for idx, element, is_modal in elements_to_try:
                    try:
                        print(f"   [Runner] 🎯 Trying element #{idx+1} ({'modal' if is_modal else 'non-modal'})")
                        element.click(timeout=5000)
                        self.wait_for_modal()
                        self.wait_for_stable()
                        print(f"   [Runner] ✅ Successfully clicked element #{idx+1}")
                        return # 成功则返回
                    except Exception as e:
                        print(f"   [Runner] ⚠️ Element #{idx+1} click failed: {e}")
                        continue
                
                # 如果所有元素都失败，尝试 modal 中的 submit 按钮
                if force_modal:
                    print(f"   [Runner] 🔍 Trying modal submit button...")
                    try:
                        # 查找 modal 中的 type="submit" 按钮
                        modal_submit_selectors = [
                            '[role="dialog"] button[type="submit"]',
                            '[role="modal"] button[type="submit"]',
                            '[aria-modal="true"] button[type="submit"]',
                            '.modal button[type="submit"]',
                            '.dialog button[type="submit"]',
                            '.chakra-modal__content button[type="submit"]',
                            '.chakra-modal__body button[type="submit"]'
                        ]
                        
                        for selector in modal_submit_selectors:
                            try:
                                count = self.page.locator(selector).count()
                                if count > 0:
                                    print(f"   [Runner] 🎯 Found {count} modal submit button(s) with selector: {selector}")
                                    
                                    # 等待按钮可见
                                    try:
                                        self.page.wait_for_selector(selector, state="visible", timeout=3000)
                                        print(f"   [Runner] ⏳ Modal submit button is now visible")
                                    except Exception:
                                        print(f"   [Runner] ⚠️ Modal submit button is not visible, trying anyway...")
                                    
                                    # 检查是否可见
                                    is_visible = self.page.locator(selector).first.is_visible()
                                    print(f"   [Runner] 👁️ Modal submit button visible: {is_visible}")
                                    
                                    # 即使不可见也尝试点击（有些按钮可能需要点击才能显示）
                                    self.page.locator(selector).first.click(timeout=5000)
                                    self.wait_for_modal()
                                    self.wait_for_stable()
                                    print(f"   [Runner] ✅ Successfully clicked modal submit button")
                                    return
                            except Exception as e:
                                print(f"   [Runner] ⚠️ Selector {selector} failed: {e}")
                                continue
                    except Exception as e:
                        print(f"   [Runner] ⚠️ Modal submit button search failed: {e}")
                
                # 如果所有元素都失败，尝试模糊匹配
                print(f"   [Runner] 🔍 Trying fuzzy text match...")
                try:
                    self.page.locator(f"text=/{target_text}/i").first.click(timeout=5000)
                    self.wait_for_modal()
                    self.wait_for_stable()
                    print(f"   [Runner] ✅ Successfully clicked using fuzzy match")
                    return
                except Exception as e:
                    print(f"   [Runner] ⚠️ Fuzzy match failed: {e}")
                    
                    # 调试：查找所有可能的 popup 元素
                    print(f"   [Runner] 🔍 Debugging: Searching for all possible popup/modal elements...")
                    popup_info = self.page.evaluate("""() => {
                        const results = [];
                        
                        // 检查所有可能的 popup 选择器
                        const selectors = [
                            '[role="dialog"]',
                            '[role="modal"]',
                            '[aria-modal="true"]',
                            '.modal',
                            '.dialog',
                            '.popup',
                            '.overlay',
                            '[data-modal="true"]',
                            '[data-popup="true"]',
                            '[data-dialog="true"]'
                        ];
                        
                        selectors.forEach(selector => {
                            const elements = Array.from(document.querySelectorAll(selector));
                            elements.forEach(el => {
                                results.push({
                                    selector: selector,
                                    tag: el.tagName,
                                    id: el.id || '',
                                    class: el.className || '',
                                    visible: el.offsetParent !== null,
                                    display: window.getComputedStyle(el).display,
                                    zIndex: window.getComputedStyle(el).zIndex,
                                    hasSignIn: el.textContent?.toLowerCase().includes('sign in')
                                });
                            });
                        });
                        
                        return results;
                    }""")
                    
                    print(f"   [Runner] 📋 Found {len(popup_info)} popup/modal elements:")
                    for i, popup in enumerate(popup_info[:20]):  # 只显示前 20 个
                        visible = "✅" if popup['visible'] else "❌"
                        has_signin = "🎯" if popup['hasSignIn'] else ""
                        print(f"      {i+1}. {visible} {has_signin} selector='{popup['selector']}' id='{popup['id']}' class='{popup['class'][:30]}' display='{popup['display']}' z-index='{popup['zIndex']}'")
                    
                    # 检查是否有 iframe
                    iframe_count = len(self.page.frames)
                    print(f"   [Runner] 🖼️ Found {iframe_count} iframe(s) on page")
                    if iframe_count > 0:
                        for i, frame in enumerate(self.page.frames):
                            print(f"      {i+1}. name='{frame.name}' url='{frame.url}'")
            else:
                raise Exception("No selectors or target_text provided for click action")
            
            # After click, wait for potential page transition
            self.wait_for_stable()
            
        elif action == "fill":
            target_desc = intent.get("target_desc")
            value = intent.get("value")
            
            if not value:
                raise Exception("No value provided for fill action")
            
            # 优先使用 AI 返回的 Selector（如果有）
            ai_selectors = intent.get("selectors", [])
            
            if ai_selectors:
                print(f"   [Runner] 🤖 Using AI-suggested selectors (priority order):")
                for i, selector in enumerate(ai_selectors, 1):
                    print(f"      {i}. {selector}")
                
                for selector in ai_selectors:
                    try:
                        # 检查选择器是否存在
                        if self.page.locator(selector).count() > 0:
                            print(f"   [Runner] ✅ Found element with selector: {selector}")
                            self.page.fill(selector, value)
                            print(f"   [Runner] ✅ Successfully filled value using AI selector")
                            return # 成功则返回
                    except Exception as e:
                        print(f"   [Runner] ⚠️ Selector '{selector}' failed: {e}")
                        continue
                
                print(f"   [Runner] ⚠️ All AI selectors failed, falling back to heuristic...")

            # 智能定位逻辑 (Fallback)
            # 如果没有 target_desc，尝试从 value 推断
            if not target_desc:
                # 尝试从 value 推断输入框类型
                if "@" in str(value):
                    target_desc = "email"
                elif len(str(value)) >= 6:
                    target_desc = "password"
                else:
                    target_desc = "input"
                print(f"   [Runner] 🤔 No target_desc provided, inferred as '{target_desc}' from value")
            
            # 尝试在所有 iframe 中查找元素
            for frame in self.page.frames:
                try:
                    # 在 iframe 中查找输入框
                    iframe_inputs = frame.evaluate("""() => {
                        const inputs = Array.from(document.querySelectorAll('input'));
                        return inputs.map(input => ({
                            type: input.type,
                            name: input.name,
                            id: input.id,
                            placeholder: input.placeholder,
                            className: input.className,
                            visible: input.offsetParent !== null
                        }));
                    }""")
                    
                    for inp in iframe_inputs:
                        if inp['visible'] and (target_desc in inp['name'].lower() or 
                                              target_desc in inp['id'].lower() or 
                                              target_desc in (inp['placeholder'] or '').lower()):
                            print(f"   [Runner] ✅ Found matching input in iframe: name='{inp['name']}' id='{inp['id']}'")
                            # 构建选择器
                            selector = ""
                            if inp['id']:
                                selector = f"#{inp['id']}"
                            elif inp['name']:
                                selector = f"input[name='{inp['name']}']"
                            else:
                                selector = f"input[type='{inp['type']}']"
                            
                            # 在 iframe 中填充
                            frame.fill(selector, value)
                            print(f"   [Runner] ✅ Successfully filled value in iframe")
                            return
                except Exception as e:
                    continue
            
            selector = self._smart_locate(target_desc)
            
            if selector:
                print(f"   [Runner] Filling '{value}' into '{target_desc}' (Heuristic Selector: {selector})")
                try:
                    self.page.fill(selector, value)
                    print(f"   [Runner] ✅ Successfully filled value using heuristic selector")
                except Exception as e:
                    raise Exception(f"Failed to fill using heuristic selector: {e}")
            else:
                raise Exception(f"Could not locate element for description: {target_desc}")

    def capture_screenshot(self, name):
        path = f"{name}.png"
        self.page.screenshot(path=path)
        print(f"   [Runner] 📸 Screenshot saved to: {path}")
        return path

    def _smart_locate(self, description):
        """
        简单的本地规则引擎，模拟 AI 视觉定位。
        在真实系统中，这里应该把 DOM 发给 GPT-4 返回 Selector。
        """
        if not description:
            return None
            
        description = description.lower()
        
        # 针对 Rakuten 登录页的特定规则 (Mocking AI Intelligence)
        if "email" in description:
            # 尝试常见的 Email 输入框特征
            candidates = [
                "input[name='email']", 
                "input[type='email']",
                "input[id*='email']",
                "input[placeholder*='email' i]",
                "input[placeholder*='Email' i]",
                "input[placeholder*='EMAIL' i]",
                "#emailAddress",
                "#email",
                "#email-input",
                "#user-email",
                "input[aria-label*='email' i]",
                "input[aria-label*='Email' i]"
            ]
            for sel in candidates:
                try:
                    if self.page.locator(sel).count() > 0:
                        return sel
                except Exception:
                    continue
                    
        if "password" in description:
            candidates = [
                "input[name='password']", 
                "input[type='password']",
                "input[id*='password']",
                "input[placeholder*='password' i]",
                "input[placeholder*='Password' i]",
                "#password",
                "#password-input",
                "#user-password",
                "input[aria-label*='password' i]",
                "input[aria-label*='Password' i]"
            ]
            for sel in candidates:
                try:
                    if self.page.locator(sel).count() > 0:
                        return sel
                except Exception:
                    continue
        
        # 通用输入框查找（如果特定查找失败）
        candidates = [
            "input[type='text']",
            "input[type='email']",
            "input[type='tel']",
            "input:not([type='hidden']):not([type='submit']):not([type='button']):not([type='checkbox']):not([type='radio'])",
            "input[autocomplete*='email' i]",
            "input[autocomplete*='username' i]",
            "input[autocomplete*='current-password' i]"
        ]
        for sel in candidates:
            try:
                if self.page.locator(sel).count() > 0:
                    return sel
            except Exception:
                continue
                    
        return None

    def close(self):
        self.browser.close()
        self.playwright.stop()
