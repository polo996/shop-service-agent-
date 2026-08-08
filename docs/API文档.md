# 淘宝智能客服系统 — API 文档

## 一、概述

- **Base URL**: `http://localhost:8000`
- **Content-Type**: `application/json`
- **认证方式**: JWT Bearer Token（`Authorization: Bearer <token>`）
- **交互式文档**: 启动后端后访问 `http://localhost:8000/docs` 查看 Swagger UI

### SSE 流式接口约定

流式对话接口使用 **Server-Sent Events (SSE)** 协议，所有事件格式为：

```
data: <JSON>\n\n
```

其中 `<JSON>` 为单行 JSON 字符串（不含换行）。每条 `data:` 行对应一个事件。

---

## 二、接口列表总览

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| POST | `/api/auth/register` | 否 | 用户注册 |
| POST | `/api/auth/login` | 否 | 用户登录 |
| GET | `/api/auth/me` | 是 | 获取当前用户信息 |
| POST | `/api/chat/stream` | 是 | **SSE 流式对话** |
| GET | `/api/sessions` | 是 | 历史会话列表 |
| GET | `/api/sessions/{session_uid}` | 是 | 会话详情（含完整对话） |
| DELETE | `/api/sessions/{session_uid}` | 是 | 删除会话 |
| GET | `/api/kb` | 是 | 知识库列表 |
| POST | `/api/kb` | 是 | 创建知识库 |
| DELETE | `/api/kb/{kb_id}` | 是(管理员) | 删除知识库 |
| GET | `/api/kb/{kb_id}/documents` | 是 | 文档列表 |
| POST | `/api/kb/{kb_id}/documents` | 是(管理员) | 上传文档 |
| POST | `/api/kb/{kb_id}/faq` | 是(管理员) | 添加 FAQ |
| DELETE | `/api/kb/{kb_id}/documents/{doc_id}` | 是(管理员) | 删除文档 |
| POST | `/api/feedback` | 是 | 提交反馈（点赞/踩） |
| GET | `/api/admin/stats` | 是(管理员) | 管理后台统计数据 |
| GET | `/api/admin/sessions` | 是(管理员) | 全量会话列表 |
| GET | `/api/health` | 否 | 健康检查 |

---

## 三、认证接口

### 3.1 用户注册

```
POST /api/auth/register
```

**请求体**：
```json
{
  "phone": "13800138000",
  "email": "user@example.com",
  "password": "123456",
  "nickname": "小明"
}
```

> `phone` 和 `email` 至少填写一项。

**响应** (200)：
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user_id": 1,
  "nickname": "小明",
  "is_admin": false
}
```

**错误** (400)：
```json
{ "detail": "该手机号已注册" }
```

---

### 3.2 用户登录

```
POST /api/auth/login
```

**请求体**：
```json
{
  "account": "13800138000",
  "password": "123456"
}
```

> `account` 可以是手机号或邮箱。

**响应** (200)：
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user_id": 1,
  "nickname": "小明",
  "is_admin": false
}
```

**错误** (401)：
```json
{ "detail": "密码错误" }
```

---

### 3.3 获取当前用户信息

```
GET /api/auth/me
Authorization: Bearer <token>
```

**响应** (200)：
```json
{
  "id": 1,
  "phone": "13800138000",
  "email": "user@example.com",
  "nickname": "小明",
  "avatar_url": "",
  "is_admin": false,
  "created_at": "2026-08-01 12:00:00"
}
```

---

## 四、对话接口（重点）

### 4.1 SSE 流式对话

```
POST /api/chat/stream
Authorization: Bearer <token>
Content-Type: application/json
```

**请求体**：
```json
{
  "session_id": "a1b2c3d4e5f6",
  "message": "我买的衣服褪色了怎么办？",
  "kb_id": null
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `session_id` | string | 否 | 会话 UID。不传则创建新会话。 |
| `message` | string | 是 | 用户消息，1-500 字 |
| `kb_id` | int | 否 | 指定知识库 ID。不传则自动路由到最佳匹配的知识库 |

**响应**：SSE 流（`Content-Type: text/event-stream`）

#### SSE 事件类型说明

##### ① status — 分析状态

```json
{
  "type": "status",
  "status": "analyzed",
  "intent": "after_sales",
  "kb_name": "默认知识库",
  "remaining_quota": 98
}
```

| 字段 | 说明 |
|------|------|
| `status` | `analyzed` = 分析完成 |
| `intent` | 意图分类：`product_inquiry` / `after_sales` / `logistics` / `complaint` / `chat` / `other` |
| `kb_name` | 使用的知识库名称 |
| `remaining_quota` | 今日剩余提问次数 |

##### ② sources — 知识来源

```json
{
  "type": "sources",
  "items": [
    {
      "doc_name": "衣服褪色了怎么办",
      "snippet": "非常抱歉给您带来不好的体验！衣服褪色属于质量问题，我们承担来回运费...",
      "score": 0.91
    }
  ]
}
```

##### ③ token — 生成的文字（逐字推送）

```json
{ "type": "token", "content": "非" }
{ "type": "token", "content": "常" }
{ "type": "token", "content": "抱" }
{ "type": "token", "content": "歉" }
```

> 前端将这些 token 拼接起来即为完整的 AI 回答。每个 token 通常是 1-3 个中文字符。

##### ④ followup — 追问建议

```json
{
  "type": "followup",
  "questions": [
    "退款多久到账？",
    "需要自己承担运费吗？",
    "可以换别的商品吗？"
  ]
}
```

##### ⑤ done — 完成

```json
{
  "type": "done",
  "session_id": "a1b2c3d4e5f6",
  "message_id": 42,
  "intent": "after_sales",
  "is_fallback": false
}
```

| 字段 | 说明 |
|------|------|
| `session_id` | 会话 UID（新创建的会话会返回，之后的请求应携带此 ID） |
| `message_id` | AI 消息 ID，用于提交反馈 |
| `is_fallback` | 是否为兜底回答（知识库无匹配结果） |

##### ⑥ error — 错误

```json
{ "type": "error", "content": "今日提问次数已达上限，请明天再来" }
```

##### ⑦ [DONE] — 流结束

```
data: [DONE]
```

#### 完整流式响应示例

```
data: {"type":"status","status":"analyzed","intent":"after_sales","kb_name":"默认知识库","remaining_quota":98}

data: {"type":"sources","items":[{"doc_name":"衣服褪色了怎么办","snippet":"非常抱歉给您带来不好的体验！衣服褪色属于质量问题...","score":0.91}]}

data: {"type":"token","content":"非"}
data: {"type":"token","content":"常"}
data: {"type":"token","content":"抱歉"}
...

data: {"type":"followup","questions":["退款多久到账？","需要自己承担运费吗？","可以换别的商品吗？"]}

data: {"type":"done","session_id":"a1b2c3d4e5f6","message_id":42,"intent":"after_sales","is_fallback":false}

data: [DONE]
```

#### 前端 SS2 接收示例（JavaScript）

```javascript
async function chatStream(sessionId, message) {
  const resp = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify({ session_id: sessionId, message }),
  });

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || ''; // 保留不完整的行

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const dataStr = line.slice(6).trim();
      if (dataStr === '[DONE]') return;

      try {
        const event = JSON.parse(dataStr);
        switch (event.type) {
          case 'token':
            appendToChat(event.content);  // 逐字显示
            break;
          case 'sources':
            showSources(event.items);     // 显示引用来源
            break;
          case 'followup':
            showFollowUps(event.questions); // 显示追问按钮
            break;
          case 'done':
            currentMessageId = event.message_id; // 供反馈使用
            currentSessionId = event.session_id;
            break;
          case 'error':
            showError(event.content);
            break;
        }
      } catch (e) {
        // 解析失败，跳过
      }
    }
  }
}
```

---

## 五、会话历史接口

### 5.1 获取历史会话列表

```
GET /api/sessions?page=1&page_size=20
Authorization: Bearer <token>
```

**响应** (200)：
```json
{
  "ok": true,
  "items": [
    {
      "session_uid": "a1b2c3d4e5f6",
      "title": "我买的衣服褪色了怎么办？",
      "status": "active",
      "last_message": "非常抱歉给您带来不好的体验！衣服褪色属于质量问题...",
      "message_count": 6,
      "created_at": "2026-08-08 10:30:00",
      "updated_at": "2026-08-08 10:32:00"
    }
  ],
  "total": 15,
  "page": 1,
  "page_size": 20
}
```

### 5.2 获取会话详情

```
GET /api/sessions/{session_uid}
Authorization: Bearer <token>
```

**响应** (200)：
```json
{
  "ok": true,
  "session": {
    "session_uid": "a1b2c3d4e5f6",
    "title": "我买的衣服褪色了怎么办？",
    "status": "active",
    "created_at": "2026-08-08 10:30:00",
    "updated_at": "2026-08-08 10:32:00",
    "messages": [
      {
        "id": 41,
        "role": "user",
        "content": "我买的衣服褪色了怎么办？",
        "intent": "after_sales",
        "sources": null,
        "feedback": null,
        "feedback_text": null,
        "follow_up_questions": null,
        "created_at": "2026-08-08 10:30:15"
      },
      {
        "id": 42,
        "role": "assistant",
        "content": "非常抱歉给您带来不好的体验...",
        "intent": "after_sales",
        "sources": [
          {
            "doc_name": "衣服褪色了怎么办",
            "snippet": "非常抱歉给您带来不好的体验！衣服褪色属于质量问题...",
            "score": 0.91
          }
        ],
        "feedback": "like",
        "feedback_text": null,
        "follow_up_questions": ["退款多久到账？", "需要自己承担运费吗？"],
        "created_at": "2026-08-08 10:30:18"
      }
    ]
  }
}
```

### 5.3 删除会话

```
DELETE /api/sessions/{session_uid}
Authorization: Bearer <token>
```

**响应** (200)：
```json
{ "ok": true, "message": "会话已删除" }
```

---

## 六、反馈接口

### 6.1 提交反馈

```
POST /api/feedback
Authorization: Bearer <token>
```

**请求体**：
```json
{
  "message_id": 42,
  "feedback": "dislike",
  "feedback_text": "回答不够详细，没有说明退货流程"
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `message_id` | int | 是 | AI 消息的 ID（来自 SSE `done` 事件） |
| `feedback` | string | 是 | `like` 或 `dislike` |
| `feedback_text` | string | 否 | 可选文字说明，最多 500 字 |

**响应** (200)：
```json
{
  "ok": true,
  "message": "感谢您的反馈！",
  "feedback": "dislike"
}
```

**错误** (404)：
```json
{ "detail": "消息不存在或不可反馈" }
```

---

## 七、知识库接口

### 7.1 知识库列表

```
GET /api/kb
Authorization: Bearer <token>
```

**响应** (200)：
```json
{
  "ok": true,
  "items": [
    {
      "id": 1,
      "name": "默认知识库",
      "description": "系统默认知识库，包含店铺常见问题",
      "embedding_model": "text2vec-base-chinese",
      "document_count": 3,
      "created_at": "2026-08-01 12:00:00"
    }
  ]
}
```

### 7.2 创建知识库

```
POST /api/kb
Authorization: Bearer <token>
```

**请求体**：
```json
{
  "name": "服装产品知识库",
  "description": "包含服装类产品的规格、材质、洗涤说明等"
}
```

**响应** (200)：
```json
{
  "ok": true,
  "kb_id": 2,
  "collection_name": "kb_服装产品知识库"
}
```

### 7.3 上传文档

```
POST /api/kb/{kb_id}/documents
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**请求**：`multipart/form-data`，字段名 `file`

| 支持的格式 | 扩展名 |
|-----------|--------|
| 纯文本 | `.txt` |
| Markdown | `.md` |
| PDF | `.pdf` |

**限制**：最大 20MB（可通过 `MAX_UPLOAD_SIZE_MB` 配置）

**响应** (200)：
```json
{
  "ok": true,
  "document": {
    "id": 5,
    "filename": "退货政策说明.pdf",
    "file_type": "pdf",
    "status": "processing",
    "created_at": "2026-08-08 11:00:00"
  }
}
```

> 文档上传后会异步解析并向量化，状态从 `processing` → `ready`（成功）或 `failed`（失败）。可通过文档列表接口查看处理状态。

### 7.4 文档列表

```
GET /api/kb/{kb_id}/documents
Authorization: Bearer <token>
```

**响应** (200)：
```json
{
  "ok": true,
  "items": [
    {
      "id": 5,
      "knowledge_base_id": 1,
      "filename": "退货政策说明.pdf",
      "file_type": "pdf",
      "file_size": 156000,
      "status": "ready",
      "chunk_count": 12,
      "error_message": null,
      "created_at": "2026-08-08 11:00:00"
    }
  ]
}
```

### 7.5 删除文档

```
DELETE /api/kb/{kb_id}/documents/{doc_id}
Authorization: Bearer <token>
```

**响应** (200)：
```json
{ "ok": true, "message": "文档已删除" }
```

> 删除同时清除向量数据。

### 7.6 添加 FAQ

```
POST /api/kb/{kb_id}/faq
Authorization: Bearer <token>
```

**请求体**：
```json
{
  "question": "如何修改收货地址？",
  "answer": "未发货订单可以在订单详情页点击「修改地址」；已发货订单请联系客服并提供新地址，我们会联系快递公司修改。"
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `question` | string | 是 | FAQ 问题，1-500 字 |
| `answer` | string | 是 | FAQ 答案，1-2000 字 |

**响应** (200)：
```json
{ "ok": true, "message": "FAQ 已添加" }
```

### 7.7 删除知识库

```
DELETE /api/kb/{kb_id}
Authorization: Bearer <token>（需要管理员）
```

**响应** (200)：
```json
{ "ok": true, "message": "知识库已删除" }
```

> 删除同时清除所有关联的文档、向量数据和物理文件。

---

## 八、管理后台接口

### 8.1 统计数据

```
GET /api/admin/stats?days=7
Authorization: Bearer <token>（需要管理员）
```

**响应** (200)：
```json
{
  "ok": true,
  "total_users": 150,
  "total_sessions": 1200,
  "total_messages": 8500,
  "feedback_like_count": 320,
  "feedback_dislike_count": 45,
  "daily_stats": [
    {
      "date": "2026-08-08",
      "total_questions": 85,
      "avg_response_time_ms": 1234.56,
      "like_count": 32,
      "dislike_count": 5,
      "intent_distribution": {
        "product_inquiry": 30,
        "after_sales": 25,
        "logistics": 15,
        "complaint": 5,
        "chat": 8,
        "other": 2
      }
    }
  ]
}
```

### 8.2 全量会话列表

```
GET /api/admin/sessions?page=1&page_size=20
Authorization: Bearer <token>（需要管理员）
```

**响应** (200)：
```json
{
  "ok": true,
  "items": [
    {
      "session_uid": "a1b2c3d4e5f6",
      "user_nickname": "小明",
      "title": "我买的衣服褪色了怎么办？",
      "status": "active",
      "message_count": 6,
      "created_at": "2026-08-08 10:30:00",
      "updated_at": "2026-08-08 10:32:00"
    }
  ],
  "total": 1200,
  "page": 1,
  "page_size": 20
}
```

---

## 九、健康检查

```
GET /api/health
```

**响应** (200)：
```json
{
  "status": "ok",
  "version": "2.0.0"
}
```

---

## 十、错误码汇总

| HTTP 状态码 | 说明 | 常见场景 |
|------------|------|---------|
| 200 | 成功 | — |
| 400 | 请求参数错误 | 消息为空、消息过长、格式不合法 |
| 401 | 未认证或 Token 过期 | Token 无效、未携带 Authorization 头 |
| 403 | 权限不足 | 非管理员访问管理接口 |
| 404 | 资源不存在 | 会话不存在、文档不存在 |
| 500 | 服务端错误 | LLM 调用失败、数据库异常 |
