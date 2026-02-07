import sys
import os
import argparse

# 将当前目录加入 path 以便导入模块
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.orchestrator import Orchestrator
from core.ai_provider import DeepSeekProvider
from runner.playwright_driver import RealPlaywrightRunner
from reporter.simple_reporter import TestReporter
from config.config_loader import Config

def main():
    parser = argparse.ArgumentParser(description="AutoFlow AI - Natural Language Test Runner")
    parser.add_argument("script_file", nargs="?", help="Path to the .apa test script file")
    args = parser.parse_args()

    # 加载配置
    config = Config()
    
    script_content = ""
    test_case_name = "test_case"
    
    if args.script_file:
        # 从文件读取
        if not os.path.exists(args.script_file):
            print(f"❌ Error: File not found: {args.script_file}")
            return
        
        # 提取 test case 名称（不带扩展名）
        test_case_name = os.path.splitext(os.path.basename(args.script_file))[0]
        
        print(f"📂 Loading test script from: {args.script_file}")
        with open(args.script_file, "r", encoding="utf-8") as f:
            script_content = f.read()
            
    else:
        # 尝试自动查找 testcase_repo 下的脚本
        base_dir = os.path.dirname(os.path.abspath(__file__))
        repo_dir = os.path.join(base_dir, "testcase_repo")
        
        found_scripts = []
        if os.path.exists(repo_dir):
            found_scripts = [f for f in os.listdir(repo_dir) if f.endswith('.apa')]
            
        if found_scripts:
            print(f"📂 Found {len(found_scripts)} scripts in 'testcase_repo'.")
            # 默认使用第一个
            selected_file = os.path.join(repo_dir, found_scripts[0])
            test_case_name = os.path.splitext(found_scripts[0])[0]
            print(f"👉 Automatically selecting the first one: {found_scripts[0]}")
            
            with open(selected_file, "r", encoding="utf-8") as f:
                script_content = f.read()
        else:
            # 默认 Demo 模式（如果用户没传参数且没有找到任何脚本）
            print("⚠️ No script file provided and no .apa files found. Running default demo...")
            script_content = """
            # My First AI Test
            open "https://www.rakuten.com/"
            click_text "Sign In"
            type in 101772394@qq.com in email input box
            type in 123456 in password input box
            click_text "Sign In"
            """
            test_case_name = "demo_test"
    
    print("-" * 40)
    print(script_content.strip())
    print("-" * 40)
    
    # 2. 初始化各个组件（使用 DeepSeekProvider，模型 deepseek-chat）
    ai_core = DeepSeekProvider(model=config.ai_model)
    runner = RealPlaywrightRunner(headless=config.browser_headless)
    reporter = TestReporter()
    
    # 传递 test_case_name 给 Orchestrator
    orchestrator = Orchestrator(ai_provider=ai_core, runner=runner, test_case_name=test_case_name)
    
    # 3. 加载并执行
    orchestrator.load_script(script_content)
    results = orchestrator.run()
    
    # 4. 生成报告
    reporter.generate_report(results)
    
    # 5. 关闭浏览器
    runner.close()

if __name__ == "__main__":
    main()
