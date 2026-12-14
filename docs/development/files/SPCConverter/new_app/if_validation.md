# if_validation.py

> 源码：`src/new_app/if_validation.py`
> SHA256：`072991C64CCF36172AB3301893A4344D597851052B42DB06E88AA905A473D2A3`
> 代码行数：121

## 2026-12-14 自制评级

parse_constant 校验表单数字格式，validate_constant 拒绝非法数与超过一位的有效小数。validate 核对原生四槽数组。

静态核对范围为四槽元数据、默认关闭与新手打收录的相关调用。无每帧整库排序，无原生历史回填。未运行游戏或打包器。
