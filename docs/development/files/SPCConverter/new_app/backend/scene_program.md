# scene_program.py

> 源码：`src/new_app/backend/scene_program.py`
> SHA256：`1208807D7B86563B187EA497FDF1CA6E60E50F7B15FE57E7A689C8500F834943`
> 代码行数：653

## 2026-12-17 发行包内置转换规则

load_catalog 按需解析内置目录，显式传入的目录仍走 read_json。_decode_json 共享大小限制、重复键、非法数值与编码检查。保留编译目标、材质及依赖身份校验，拒绝未知目录。仅编译 SCENE 时解析，无普通谱常驻目录对象。已验证 72 项资源、24 项成员与反例。
