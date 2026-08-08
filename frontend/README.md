# 客服系统 — 前端

## 技术栈

- **Vue 3.5** — Composition API (`<script setup>`)
- **TypeScript 5.6** — 类型安全
- **Vite 6** — 构建工具
- **Pinia 2** — 状态管理
- **Vue Router 4** — 路由
- **Axios** — HTTP 客户端
- **ECharts 5** + vue-echarts — 管理后台图表
- **marked** — Markdown 渲染

## 快速启动

### 1. 安装依赖

```bash
cd frontend
npm install
```

### 2. 启动开发服务器

```bash
npm run dev
```

默认启动在 `http://localhost:5173`，API 请求自动代理到 `http://localhost:8000`。

### 3. 构建生产版本

```bash
npm run build
```

产出在 `dist/` 目录，部署到 Nginx 或 CDN。

## 项目结构

```
frontend/
├── src/
│   ├── main.ts                  # 入口
│   ├── App.vue                  # 根组件
│   ├── router/
│   │   └── index.ts             # 路由配置
│   ├── stores/
│   │   └── auth.ts              # 认证状态（Pinia）
│   ├── api/
│   │   └── index.ts             # Axios 实例
│   ├── composables/
│   │   └── useSSE.ts            # SSE 流式对话
│   └── views/
│       ├── LoginView.vue        # 登录/注册
│       ├── ChatView.vue         # 对话界面
│       ├── SessionListView.vue  # 历史会话
│       ├── SessionDetailView.vue # 会话详情
│       ├── KnowledgeBaseView.vue # 知识库管理
│       └── AdminView.vue        # 管理后台
├── package.json
├── vite.config.ts               # Vite 配置（含 API 代理）
├── tsconfig.json
├── index.html
└── README.md
```

## 页面说明

| 路由 | 页面 | 说明 |
|------|------|------|
| `/login` | 登录页 | 手机号/邮箱 + 密码登录注册 |
| `/chat` | 对话页 | 主聊天界面，SSE 流式对话 |
| `/chat/:sessionId` | 历史对话 | 加载指定会话的对话 |
| `/sessions` | 会话列表 | 历史会话列表 |
| `/sessions/:sessionId` | 会话详情 | 查看完整对话记录 |
| `/kb` | 知识库 | 管理知识库和文档 |
| `/admin` | 管理后台 | 统计数据 + 全量会话（需管理员） |

## Vite 代理配置

开发环境下，`/api` 请求自动代理到后端：

```typescript
// vite.config.ts
export default defineConfig({
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
```

## 环境要求

- Node.js ≥ 18
- npm ≥ 9
