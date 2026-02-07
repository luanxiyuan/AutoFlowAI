# Backlog - 待解决问题

## 1. 第五步骤找 Sign In 按钮的问题

### 问题描述
- 第 5 步：`click_text "Sign In" button in the popup window`
- AI 返回的是 header 中的 `#sign_in_header_button`，而不是 modal 中的按钮
- Modal 中的按钮没有 ID，只有 class 和 type 属性
- Modal 中的按钮文本为空或不可见

### 根本原因
1. **AI 上下文理解问题**：AI 没有正确理解 "in the popup window" 的上下文
2. **Modal 按钮特征**：
   - 没有 ID 属性
   - 文本为空或不可见
   - 只有 class 和 type 属性（如 `type="submit"`）
3. **DOM 截断问题**：之前限制了 DOM 长度，导致 modal 中的按钮被截断

### 已尝试的解决方案
- ✅ 移除 DOM 长度限制（从 50000 改为无限制）
- ✅ 改进 AI 提示词，强调上下文优先级
- ✅ 添加 fallback 逻辑，查找 modal 中的 submit 按钮
- ✅ 添加详细的调试信息

### 待验证的解决方案
- [ ] 验证移除 DOM 长度限制后，AI 能否看到 modal 中的按钮
- [ ] 验证改进的 AI 提示词是否生效
- [ ] 验证 fallback 逻辑是否能找到 modal 中的 submit 按钮

---

## 2. 自动等待需要优化

### 问题描述
- 当前的 `wait_for_modal()` 只等待常见的选择器
- 可能无法适应所有网站的 modal 实现
- 等待时间可能不够长

### 当前实现
```python
def wait_for_modal(self, timeout=5000):
    modal_selectors = [
        '[role="dialog"]',
        '[role="modal"]',
        '.modal',
        '.dialog',
        '.popup',
        '[aria-modal="true"]'
    ]
```

### 优化方向
- [ ] 增加更多的 modal 选择器（如 `.chakra-modal__content`）
- [ ] 增加等待时间（从 5 秒增加到 10 秒）
- [ ] 添加重试机制
- [ ] 添加动态等待（等待特定元素出现，而不是等待 modal 容器）

---

## 3. Test Case 支持 ID 参数

### 问题描述
- 当前的测试用例只支持自然语言指令
- 对于明确的元素 ID，不需要 AI 解析，可以直接执行
- 可以提高执行效率和准确性

### 功能需求
支持在测试用例中直接指定元素 ID，格式如下：

#### 1. 点击指定 ID 的元素
```
click_id #email-auth-btn
```

#### 2. 填充指定 ID 的输入框
```
fill_id #email "user@example.com"
fill_id #password "123456"
```

#### 3. 选择指定 ID 的下拉框
```
select_id #category "Electronics"
```

#### 4. 悬停在指定 ID 的元素上
```
hover_id #user-menu
```

### 实现方案
- [ ] 在 Orchestrator 中添加 ID 参数解析逻辑
- [ ] 支持新的指令格式：`click_id`, `fill_id`, `select_id`, `hover_id`
- [ ] 当检测到 ID 参数时，跳过 AI 解析，直接执行
- [ ] 添加参数验证，确保 ID 格式正确（以 # 开头）

### 优势
1. **提高效率**：跳过 AI 调用，直接执行操作
2. **提高准确性**：直接使用 ID，避免 AI 解析错误
3. **降低成本**：减少 AI API 调用次数
4. **提高可维护性**：测试用例更明确，更容易理解

### 示例对比

#### 当前方式（需要 AI）
```
click_text "Sign In" button in the popup window
type in email input box
```

#### 新方式（直接 ID）
```
click_id #email-auth-btn
fill_id #email "user@example.com"
```

---
