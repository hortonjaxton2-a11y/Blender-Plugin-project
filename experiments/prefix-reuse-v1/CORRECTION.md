# 类型身份比较的修正

首次 1,324 个模型内比较与 8 个专项检查通过后，源码审查发现 PC1 初版使用原数据传输 codec 的字符串作为原始数据身份。该 codec 把 Fraction(1, 2) 写成含 `$q` 的字典标记，无法区分该数值与调用方直接传入的同形普通字典。

这破坏了“完整初态与原始载荷未变”的实现前提：在 Python 直接调用接口的异常输入中，旧候选可能继续返回缓存的 SAFE，而独立参照和原区域缓存都返回 UNKNOWN。已在修改前保存两个反例，分别改变初态数值和被确认操作的数值载荷，见 `results/prefix-reuse-v1/2026-11-26/key-collision-before/`。其 summary 为 counterexamples_confirmed，不能算作通过结果。

修正后的证书格式为 PC1-confirmation-prefix-v2-typed。以递归类型树保存并比较内部身份，区分数值、字典、列表、元组等；不将传输编码直接当作类型身份。原始输入不能形成同一类型树时回退既有检测，不放宽模型。没有改变数学判定契约或旧缓存／参照代码。

两个异常输入用显式类型描述保存，避免在反例文件中又被 codec 自动转换成数值。`encoding_guard.py` 可重构同一输入；`key-collision-before` 保存修正前源码，`key-collision-fixed` 验证修正后 UNKNOWN 且不命中。主集和专项均按修正后源码另起 corrected／guards-corrected 目录，初次记录保留且不重复累计。

这属于候选实现的正确性修复，不是算法创新。有限模型内通过并不能取代类型／契约边界检查。
