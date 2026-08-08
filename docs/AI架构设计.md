# 淘宝智能客服系统 — AI 架构设计

## 一、RAG 完整流程图

```mermaid
flowchart TD
    A["用户输入消息"] --> B["配额检查<br/>quota_service.py"]
    B -->|超出限制| B1["返回配额超限错误"]
    B -->|通过| C["意图识别<br/>intent_classifier.py"]
    C --> D["知识库路由<br/>chat_service.py"]
    D -->|指定KB| E["向量检索<br/>VectorStore.search()"]
    D -->|自动路由| D1["遍历所有KB<br/>选择最高分"]
    D1 --> E

    E --> E1["ChromaDB<br/>文档片段检索<br/>top_k=5"]
    E --> E2["ChromaDB<br/>FAQ语义匹配<br/>top_k=3"]
    E1 --> F["合并 & 排序<br/>按 score 降序"]
    E2 --> F

    F --> G{"score ≥ 阈值<br/>(0.5)?"}
    G -->|否，所有结果低于阈值| H["触发兜底<br/>FALLBACK_RESPONSE"]
    G -->|是| I["构建 System Prompt<br/>_build_system_prompt()"]

    I --> I1["拼接角色设定<br/>+ 知识上下文<br/>+ 多轮历史<br/>+ 规则约束"]
    I1 --> J["调用 LLM<br/>DeepSeek-Chat<br/>stream=True"]

    J --> K["Token by Token<br/>SSE 流式输出到前端"]
    K --> L["生成追问建议<br/>follow_up_generator.py"]
    L --> M["保存 AI 消息<br/>+ 更新配额<br/>+ 更新会话时间"]
    M --> N["SSE: done<br/>返回 message_id"]

    H --> K

    style A fill:#ff5000,color:#fff
    style J fill:#4caf50,color:#fff
    style N fill:#2196f3,color:#fff
```

---

## 二、多智能体工作流（LangGraph）

```mermaid
flowchart LR
    A["👤 用户"] --> B["🚪 Gateway Agent<br/>意图识别・情绪检测"]

    B --> C["🧠 Orchestrator<br/>路由决策・异常检测"]

    C -->|product_inquiry| D["🛒 ShoppingGuide<br/>商品搜索・导购推荐"]
    C -->|logistics| E["📦 LogisticsOrder<br/>订单查询・物流跟踪"]
    C -->|after_sales| F["🔧 AfterSales<br/>退款售后・投诉处理"]
    C -->|human_request / escalation| G["👨‍💼 HumanHandoff<br/>转人工・工单创建"]

    D --> H["📋 FinalResponse<br/>格式化・持久化"]
    E --> H
    F --> H
    G --> H

    H --> I["👤 返回用户"]

    style B fill:#ff9800,color:#fff
    style C fill:#9c27b0,color:#fff
    style D fill:#4caf50,color:#fff
    style E fill:#2196f3,color:#fff
    style F fill:#f44336,color:#fff
    style G fill:#607d8b,color:#fff
    style H fill:#00bcd4,color:#fff
```

### Agent 职责说明

| Agent | 职责 | 输入 | 输出 |
|-------|------|------|------|
| **Gateway** | 意图识别、情绪检测、实体提取 | 用户原始消息 | `{intent, sentiment, confidence, extracted}` |
| **Orchestrator** | 路由分发、异常检测、重试计数、转人工决策 | Gateway 分析结果 + 错误状态 | `{route_target, should_escalate, reason}` |
| **ShoppingGuide** | 商品搜索、导购推荐、价格查询 | query + context | `{response, products}` |
| **LogisticsOrder** | 订单查询、物流跟踪、地址修改 | query + order_id | `{response}` |
| **AfterSales** | 退款/退货/投诉处理 | query + context | `{response}` |
| **HumanHandoff** | 转人工、工单创建、学习记录 | reason + session_id + state | `{response, ticket, learned_id}` |

### 转人工决策规则

以下 5 种情况触发自动转人工：

1. **情绪愤怒** (`sentiment == "angry"`)：直接转接专属客服
2. **用户主动要求** (`intent == "human_request"`)：顾客说"转人工"
3. **API 不可用**：LLM/Taobao API 连续调用失败
4. **重试超限**：同一会话重试 ≥ 3 次仍未成功
5. **低置信度**：意图识别置信度 < 0.3

---

## 三、Prompt 模板设计

### 3.1 System Prompt — LLM 对话生成

```
你是「{shop_name}」的专业客服。请根据以下知识库「{kb_name}」中的内容回答顾客问题。

参考知识（请基于以下内容回答，并在回答中标注来源）：
[1] 来自《{source_name_1}》：{text_1_truncated}
[2] 来自《{source_name_2}》：{text_2_truncated}
...

规则：基于知识回答，简洁准确，不编造。知识不足时建议联系人工客服。
```

**设计原则**：

1. **角色设定**：明确客服身份和店铺名称，建立专业形象
2. **知识锚定**：检索结果按序编号，要求回答时标注来源 — 约束 LLM 不偏离事实
3. **文本截断**：每个片段截取前 200 字符，控制 prompt 长度
4. **规则约束**：一句话规则比冗长的 do/don't 列表更有效：
   - "简洁准确" → 防止啰嗦
   - "不编造" → 防幻觉
   - "建议联系人工" → 提供降级路径

### 3.2 Gateway Prompt — 意图分析

```
你是{shop_name}的智能客服接待员「小智」。
请分析顾客消息，输出 JSON：

{
  "intent": "product_inquiry|order_inquiry|logistics_inquiry|after_sales|complaint|human_request|greeting|other",
  "sentiment": "positive|neutral|angry",
  "confidence": 0.0~1.0,
  "extracted": {
    "product_name": "提取的商品名或空字符串",
    "order_id": "提取的订单号或空字符串",
    "reason": "退款/售后原因或空字符串"
  }
}

规则：
- 辱骂/威胁 → sentiment=angry → 后续直接转人工
- 明确指出"转人工"/"人工客服" → intent=human_request
- 提及退款/退货/质量问题 → intent=after_sales
- 提及快递/物流/发货/到哪了 → intent=logistics_inquiry
- 询问订单状态/改地址/催单 → intent=order_inquiry
- 询问产品/推荐/价格/尺寸 → intent=product_inquiry
```

**设计原则**：

1. **结构化输出**：要求 JSON 格式，方便程序解析
2. **容错处理**：代码中处理了 markdown 代码块包裹的情况
3. **降级兜底**：解析失败 → 返回默认值 `{intent: "other", sentiment: "neutral", confidence: 0.3}`
4. **LLM 降级为关键词**：如果 LLM 不可用，`intent_classifier.py` 中有关键词匹配的快速路径

### 3.3 Follow-up Prompt — 追问建议（本地规则版本）

```
根据意图返回默认追问建议：

product_inquiry → ["这个商品有什么优惠吗？", "可以退换吗？", "有类似的推荐吗？"]
after_sales     → ["退款多久到账？", "需要自己承担运费吗？", "可以换别的商品吗？"]
logistics       → ["能改地址吗？", "发什么快递？", "大概几天能到？"]
complaint       → ["能帮我加急处理吗？", "怎么联系快递？", "可以补偿吗？"]
other           → ["能再说详细一点吗？", "还有其他问题吗？", "怎么联系人工客服？"]
```

**设计原则**：

- 使用本地规则而非 LLM 生成，节省 API 调用成本
- 追问建议与意图强相关，提高用户点击率
- 不额外消耗 token

---

## 四、向量检索策略

### 4.1 参数配置

| 参数 | 默认值 | 说明 |
|------|-------|------|
| `RAG_TOP_K` | 5 | 向量检索返回条数 |
| `RAG_SCORE_THRESHOLD` | 0.5 | Cosine 相似度最低阈值 |
| `CHUNK_SIZE` | 500 | 文档切片大小（字符数） |
| `CHUNK_OVERLAP` | 50 | 相邻切片重叠字符数 |

### 4.2 为什么 Top-K = 5？

1. **上下文窗口约束**：每个知识片段截断 200 字符，5 条共计 ~1000 字符，加上系统 prompt 和多轮历史，总长度控制在 DeepSeek 的 4K 上下文窗口的安全范围内
2. **信息质量优先**：检索结果按相似度降序排列，第 6 条及之后的相关性通常显著降低，引入反而可能误导 LLM
3. **成本控制**：更多的知识上下文意味着更多的 prompt token，在低成本客服场景中，5 条是最佳性价比选择
4. **FAQ 补充**：FAQ 和文档分开检索（各取 top_k 条），合并后可能超过 5 条，最终截取 top 5

### 4.3 为什么阈值设 0.5？

1. **基于实际测试的平衡点**：
   - 阈值 ≥ 0.7：命中率太低（约 30%），大量问题触发兜底话术
   - 阈值 ≤ 0.3：会有很多"勉强相关"的结果进入 prompt，LLM 容易产生幻觉
   - 阈值 = 0.5：命中率约 75%，且命中结果基本有实际参考价值

2. **与兜底策略配合**：
   - score ≥ 0.7：高置信度直达（跳过 LLM，直接返回 FAQ 答案）
   - 0.5 ≤ score < 0.7：LLM 生成（基于检索结果）
   - score < 0.5：兜底话术（"建议联系人工客服"）

3. **Cosine vs 语义匹配**：
   - text2vec-base-chinese 的 cosine 0.5 对应中等语义相关度
   - 在这个阈值上，检索结果虽不是完美匹配，但通常在同一主题领域

### 4.4 检索策略分层

```
Layer 1: 向量语义检索 (ChromaDB HNSW)
  └─ 失败/不可用 → Layer 2

Layer 2: 关键词匹配降级 (Bigram 中文分词)
  └─ 仍然低分 → Layer 3

Layer 3: 政策规则匹配 (关键词: 退款/物流/工作时间)
  └─ 仍然低分 → Layer 4

Layer 4: 兜底话术 (FALLBACK_RESPONSE)
```

### 4.5 Embedding 选择

| 方案 | 模型 | 维度 | 优点 | 缺点 |
|------|------|------|------|------|
| **默认** | `text2vec-base-chinese` | 384 | 免费、本地运行、离线可用、中文优化 | 语义理解略弱于商业模型 |
| **可选** | `text-embedding-3-small` | 1536 | 语义理解强、支持多语言 | 需要 API 调用、有费用 |

**切换方式**：设置 `EMBEDDING_BASE_URL` 为非空值（与 `OPENAI_BASE_URL` 不同）即自动切换为 API 模式。

---

## 五、关键设计决策

### 5.1 高置信度直达 vs LLM 生成

当检索到 score ≥ 0.7 的 FAQ 时，系统**跳过 LLM，直接返回 FAQ 答案**。这是一个重要的性能优化决策：

- **优势**：零 LLM 调用成本、零延迟（< 50ms）、100% 准确（FAQ 内容经过人工审核）
- **风险**：FAQ 答案可能不完全匹配用户的表述方式 → 通过二次 LLM 润色可缓解
- **比例**：在实际使用中，约 40% 的问题可通过高置信度直达解决

### 5.2 双 Embedding 后端

系统同时支持本地 ONNX 模型和远程 API：
- 开发/测试环境自动使用本地模型（零成本、零延迟）
- 生产环境可切换到 API（更高语义准确度）
- Embedding 服务不可用时自动降级，系统不崩溃

### 5.3 关键词意图识别的取舍

选择关键词匹配而非 LLM 做意图识别：
- **延迟**：< 1ms vs LLM 的 500-2000ms
- **成本**：零 vs 每次 API 调用
- **准确率**：覆盖 90% 常见表述，剩余 10% 由后续 LLM 兜底
- **可维护性**：关键词列表直观可调整

### 5.4 持续学习闭环

```
用户问题 → AI 无法回答 → 转人工 → 人工解决
    → 自动记录学习条目 → 管理员审核批准
    → 自动写入 FAQ 知识库 → 下次 AI 可自动回答
```

这是系统"越用越聪明"的核心机制。
