class FlowReport:
    def __init__(self) -> None:
        self.passed_check_count = 0
        self.failed_check_count = 0

    def record_check(self, check_name: str, *, passed: bool, detail: str) -> None:
        print(f"{'PASS' if passed else 'FAIL'} {check_name}: {detail}", flush=True)
        if passed:
            self.passed_check_count += 1
        else:
            self.failed_check_count += 1
