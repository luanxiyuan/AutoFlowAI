# AutoFlow AI: 复杂交互处理设计规范 (Design Specs)

## 1. 核心挑战
自然语言自动化测试在面对复杂 UI 组件（如下拉列表、分段控制器、树形菜单、日期选择器）时，主要面临以下挑战：
*   **非标准化实现**：许多 Dropdown 并非 `<select>` 标签，而是由 `div` + `ul/li` 甚至更复杂的嵌套结构组成。
*   **状态依赖**：很多操作需要前置条件（如必须先点击父菜单，子菜单才会加载）。
*   **语义歧义**：页面上可能存在多个 "Open" 或 "Select"，需要上下文消歧。

## 2. 解决方案：意图驱动的多阶段交互 (Intent-Driven Multi-Stage Interaction)

我们引入 **Smart Component Resolver (SCR)** 机制，将单一的自然语言指令转化为多步执行计划。

### 2.1 架构流程
1.  **Snapshot Capture**: 获取当前 DOM Tree (精简版) + Screenshot。
2.  **Component Identification**: AI 分析截图和 DOM，识别用户指代的是哪种 UI 模式（Pattern）。
3.  **Strategy Selection**: 根据 UI 模式选择交互策略。
4.  **Action Synthesis**: 生成原子操作序列。

---

## 3. 典型组件交互策略

### 3.1 复杂下拉列表 (Custom Dropdown)

**用户指令**: `select "Option B" from the "Status" dropdown`

**AI 识别逻辑**:
*   AI 在页面中寻找文本为 "Status" 的 Label。
*   AI 发现 Label 附近有一个 `div` 具有 `role="combobox"` 或类似的视觉特征（下箭头图标）。
*   AI 判断这是一个需要点击才能展开的自定义控件。

**生成的执行序列 (Action Plan)**:
```json
{
  "strategy": "composite_selection",
  "steps": [
    {
      "step": 1,
      "action": "click",
      "target": "locator('div.status-trigger')",
      "reason": "Expand the dropdown options"
    },
    {
      "step": 2,
      "action": "wait_for_visibility",
      "target": "locator('ul.options-list')",
      "reason": "Wait for animation"
    },
    {
      "step": 3,
      "action": "click",
      "target": "locator('li:has-text(\"Option B\")')",
      "reason": "Select the target option"
    }
  ]
}
```

### 3.2 分段控制器 / 按钮组 (Segment Set / Radio Group)

**用户指令**: `choose "Yearly" from the billing cycle options`

**AI 识别逻辑**:
*   AI 搜索 "Yearly" 文本。
*   **关键点**：AI 验证 "Yearly" 是否与 "Monthly", "Quarterly" 等兄弟元素并列，且处于同一个父容器中。
*   AI 确认父容器的上下文与 "billing cycle" 语义相关。

**定位策略**:
*   **Scoped Locator**: 避免全局搜索 `text="Yearly"`（可能误点文章标题）。
*   使用 `page.locator(".billing-group").get_by_text("Yearly").click()` 确保范围准确。

### 3.3 级联菜单 / 树形控件 (Cascading Menu / Tree)

**用户指令**: `select "Preferences" > "Display" > "Dark Mode"`

**AI 递归策略**:
1.  找到 "Preferences" -> 点击 -> 等待子菜单。
2.  在新的上下文中寻找 "Display" -> 点击 -> 等待子菜单。
3.  寻找 "Dark Mode" -> 点击。

### 3.4 日期选择器 (Complex Date Picker)

**用户指令**: `set date to "2024-12-25" in "Departure" field`

**挑战**:
*   大多数日期控件不能直接输入文本，必须通过点击日历 UI。
*   需要处理“翻页”（切换月份/年份）。

**AI 执行策略**:
1.  **Trigger**: 点击日历图标或输入框，弹出日历面板。
2.  **State Analysis**: 
    *   读取当前日历显示的 Month/Year (e.g., "February 2024").
    *   计算目标 ("December 2024") 与当前的差距。
3.  **Navigation Loop**: 
    *   生成 `click_next_month` 动作，执行 10 次。
    *   或者点击 "Year" 下拉框直接选择 2024。
4.  **Selection**: 点击文本为 "25" 且未被禁用的 `td` 或 `button`。

### 3.5 拖拽排序 / 看板 (Drag and Drop)

**用户指令**: `move "Task A" to "Done" column`

**AI 识别逻辑**:
*   **Source**: 识别包含 "Task A" 的卡片元素。
*   **Target**: 识别表头或容器包含 "Done" 的区域。

**生成的执行序列**:
```json
{
  "strategy": "drag_and_drop",
  "steps": [
    {
      "action": "drag_to",
      "source_selector": ".kanban-card:has-text('Task A')",
      "target_selector": ".kanban-column:has-text('Done')",
      "verification": "wait_for_element_state(source, 'detached')" 
    }
  ]
}
```

### 3.6 滑块控制 (Sliders)

**用户指令**: `set volume to 80%` 或 `set price range between $100 and $500`

**AI 计算策略**:
1.  **Geometry Analysis**: 获取滑块轨道的 BoundingBox (width, height, x, y)。
2.  **Coordinate Calculation**: 
    *   目标 80% -> `target_x = x + (width * 0.8)`。
3.  **Action**: 
    *   `hover` -> `mouse_down` -> `mouse_move(target_x, y)` -> `mouse_up`。

### 3.7 悬停触发菜单 (Hover Menus / Tooltips)

**用户指令**: `hover over "User Profile" and click "Logout"`

**AI 策略**:
*   显式支持 `hover` 动作。
*   **隐式处理**: 如果用户直接说 `click "Logout"`，但 "Logout" 此时不可见（隐藏在菜单里）：
    *   AI 分析 DOM 树，发现 "Logout" 在 "User Profile" 的子树下。
    *   AI 自动插入前置动作: `hover "User Profile"`。

### 3.8 Shadow DOM & Iframes (隔离环境)

**用户指令**: `click "Pay Now"` (按钮在 Stripe 的 iframe 里)

**AI 穿透策略**:
*   **全局搜索失败后**: 如果主文档找不到 "Pay Now"。
*   **Deep Search**: 遍历页面所有 iframe 和 shadow roots。
*   **Context Switch**: 自动切换 Playwright 的 Frame 对象进行操作。


---

## 4. 自愈与容错 (Self-Healing)

如果按照策略执行失败（例如点击触发器后，菜单没有弹出）：
1.  **Error Catch**: 捕获 Playwright Timeout Error。
2.  **Re-Analyze**: 重新截图，AI 分析当前状态。
    *   *推测原因*: "Maybe the dropdown opens on hover, not click."
3.  **Retry**: 生成新策略（尝试 `hover` 代替 `click`）并重试。

## 5. 数据结构定义

为了支持上述逻辑，我们在后端维护如下数据结构：

```python
class InteractionPlan:
    component_type: str  # e.g., 'native_select', 'custom_dropdown', 'radio_group'
    confidence: float    # AI 对该判断的置信度 (0.0 - 1.0)
    steps: List[ActionStep]
    
class ActionStep:
    action: str          # 'click', 'hover', 'type', 'wait'
    selector: str        # Playwright selector or coordinate
    verification: str    # Optional condition to verify success
```
