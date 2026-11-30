# 炉况复核台

使用 Python 3.11、Playwright 1.56.0 与配套 Chromium。 仓库数据用于本地合成联调。

`materials/crew.json` 记录表中时刻为同一天 UTC，区间为左闭右开。现场证明由对应台位管理方发出。

运行已有资料与环境检查：

```sh
python3 -m unittest discover -s tests -v
```

用虚拟认证器生成登记与断言的原始资料。虚拟凭据随首次捕获创建，原始数据为标准 Base64，凭据标识遵从 WebAuthn。

```sh
python3 -m tests.test_authenticator field-1 synthetic-review
```

`credential_id` 对应本次登记，`public_key_der` 是浏览器导出的 SPKI，`origin` 为本次本机页面来源。运行间端口可能改变。登记资料与台位在场证明来自不同来源，后者见 `site_claims`。数据不含已经发布的复核意见。

`python3 record_peer.py 7804 /tmp/workshop-notes.db` 启动车间记录端。 `POST /records` 接收含提交号 `id` 和意见对象 `payload` 的 JSON。 `GET /receipts/{id}` 查意见原文及接受时刻。用请求头 `X-Lab-Reply: drop` 可以模拟实际写入后断开。
