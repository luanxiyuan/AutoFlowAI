import json
from datetime import datetime

class TestReporter:
    def generate_report(self, results):
        report = {
            "timestamp": datetime.now().isoformat(),
            "total_steps": len(results),
            "passed": len([r for r in results if r["status"] == "pass"]),
            "failed": len([r for r in results if r["status"] == "fail"]),
            "details": results
        }
        
        print("\n" + "="*50)
        print("📊 TEST EXECUTION REPORT")
        print("="*50)
        print(json.dumps(report, indent=2))
        return report
