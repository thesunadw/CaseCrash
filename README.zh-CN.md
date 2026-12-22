# CaseCrush：自动对拍与反例缩减

面向 ICPC、蓝桥杯、Codeforces、洛谷等算法竞赛的本地调试工具。自动用随机数据比较暴力解和优化解，发现 WA、运行错误或超时后，尽可能缩小反例，并生成独立 HTML 报告。

## 使用

安装 Python 3.10 或以上版本；C++ 示例需要 PATH 中存在 g++。在项目根目录执行：

```bash
python examples/max-subarray/build.py
python -m casecrush examples/max-subarray/config.json --case-seed 42 --out report
```

示例程序故意存在最大子数组和的边界错误。工具会返回退出码 1，并将 24 个负数的失败输入缩减为：

```text
1
-1
```

正确答案为 -1，错误程序输出 0。打开 `report/report.html` 查看报告。也可以查看仓库中的 `demo/report.html`。

## 配置自己的对拍程序

参照 `examples/max-subarray/config.json` 修改 generator（数据生成器）、reference（可信暴力解）、candidate（待测解）、validator（可选的合法性检查器）。命令使用 JSON 数组，每个元素为独立参数。所有命令相对于配置文件目录执行。生成器接收 `{seed}` 参数，应当能确定性地生成相同数据。

```bash
python -m casecrush examples/max-subarray/config.json --cases 500 --seed 2026
python -m casecrush examples/max-subarray/config.json --replay casecrush-report/counterexample.in
```

支持按 token 或精确文本比较，按行缩减、按带长度的整数数组缩减或不缩减。建议编写 validator 防止产生不符合题目约束的数据。缩减是启发式算法，不保证全局最小，也不保证保留相同的底层错误原因。

## 安全与限制

仅运行可信的本地代码；工具不提供沙箱、内存隔离或输出大小限制，且不保证终止被测程序创建的所有子进程。不要用于直接运行未知来源的可执行文件。超时可能受系统负载影响。暴力解本身必须正确。

## 测试与许可

`python -m unittest discover -s tests -v`。MIT 开源协议。欢迎提交 Issue 和 PR。
