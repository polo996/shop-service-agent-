<script setup lang="ts">
import { ref, nextTick, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useSSE } from '@/composables/useSSE'
import { marked } from 'marked'
import api from '@/api'

interface Message {
  role: 'user' | 'assistant' | 'system'
  content: string
  sources?: Array<{ doc_name: string; snippet: string; score: number }>
  feedback?: string | null
  feedback_text?: string | null
  followUp?: string[]
  intent?: string
  messageId?: number
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { isStreaming, sendMessage, abort } = useSSE()

const messages = ref<Message[]>([])
const inputText = ref('')
const sessionId = ref<string | null>(null)
const currentMsgId = ref<number | null>(null)
const knowledgeBases = ref<Array<{ id: number; name: string }>>([])
const selectedKbId = ref<number | null>(null)
const streamingContent = ref('')
const followUpQuestions = ref<string[]>([])
const sources = ref<Array<{ doc_name: string; snippet: string; score: number }>>([])
const chatContainer = ref<HTMLElement | null>(null)
const sidebarOpen = ref(false)
const remainingQuota = ref<number | null>(null)

async function loadKBs() {
  try {
    const { data } = await api.get('/kb')
    knowledgeBases.value = data.items || []
  } catch {}
}

async function loadSession(sid: string) {
  try {
    const { data } = await api.get(`/sessions/${sid}`)
    messages.value = data.session.messages.map((m: any) => ({
      role: m.role,
      content: m.content,
      sources: m.sources,
      feedback: m.feedback,
      feedback_text: m.feedback_text,
      followUp: m.follow_up_questions,
      intent: m.intent,
      messageId: m.id,
    }))
  } catch {}
}

onMounted(async () => {
  await auth.fetchUser()
  loadKBs()
  const sid = route.params.sessionId as string
  if (sid) {
    sessionId.value = sid
    loadSession(sid)
  }
})

watch(() => route.params.sessionId, (sid) => {
  if (sid) {
    sessionId.value = sid as string
    loadSession(sid as string)
  } else {
    messages.value = []
    sessionId.value = null
  }
})

function scrollBottom() {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight
    }
  })
}

async function send() {
  const text = inputText.value.trim()
  if (!text || isStreaming.value) return
  if (text.length > 500) {
    alert('消息长度不能超过 500 字')
    return
  }

  messages.value.push({ role: 'user', content: text })
  inputText.value = ''
  streamingContent.value = ''
  followUpQuestions.value = []
  sources.value = []
  scrollBottom()

  await sendMessage(text, sessionId.value, selectedKbId.value, {
    onToken(token) {
      streamingContent.value += token
      scrollBottom()
    },
    onStatus(status) {
      if (status.remaining_quota !== undefined) {
        remainingQuota.value = status.remaining_quota
      }
    },
    onSources(items) {
      sources.value = items
    },
    onFollowUp(questions) {
      followUpQuestions.value = questions
    },
    onDone(data) {
      if (data.session_id && !sessionId.value) {
        sessionId.value = data.session_id
        router.replace(`/chat/${data.session_id}`)
      }
      currentMsgId.value = data.message_id
      messages.value.push({
        role: 'assistant',
        content: streamingContent.value,
        sources: sources.value,
        followUp: followUpQuestions.value,
        intent: data.intent,
        messageId: data.message_id,
      })
      streamingContent.value = ''
      scrollBottom()
    },
    onError(err) {
      messages.value.push({ role: 'system', content: `❌ ${err}` })
    },
  })
}

function sendFollowUp(q: string) {
  inputText.value = q
  send()
}

const feedbackTextMap = ref<Record<number, string>>({})
const showFeedbackInput = ref<number | null>(null)

function toggleFeedback(msg: Message, type: 'like' | 'dislike') {
  if (!msg.messageId) return
  // 如果已经点了同样的反馈，取消
  if (msg.feedback === type) {
    msg.feedback = null
    showFeedbackInput.value = null
    return
  }
  msg.feedback = type
  // 显示文字反馈输入框
  showFeedbackInput.value = msg.messageId
  feedbackTextMap.value[msg.messageId] = ''
  // 自动聚焦
  nextTick(() => {
    const el = document.querySelector<HTMLInputElement>('.feedback-text-input')
    el?.focus()
  })
}

async function submitFeedbackText(msg: Message) {
  if (!msg.messageId) return
  const text = feedbackTextMap.value[msg.messageId]?.trim() || ''
  try {
    await api.post('/feedback', {
      message_id: msg.messageId,
      feedback: msg.feedback,
      feedback_text: text || undefined,
    })
    msg.feedback_text = text || undefined
  } catch {}
  showFeedbackInput.value = null
}

function cancelFeedbackInput(msg: Message) {
  showFeedbackInput.value = null
  // 如果还没提交过，保留 feedback 状态但不发送，或者回退
  // 这里保留 feedback 状态（仅前端），用户可以重新点击来提交
}

function newChat() {
  messages.value = []
  sessionId.value = null
  streamingContent.value = ''
  followUpQuestions.value = []
  sources.value = []
  router.push('/chat')
}

function renderMarkdown(text: string): string {
  return marked(text, { breaks: true }) as string
}

const intentMap: Record<string, { label: string; color: string }> = {
  product_inquiry: { label: '产品咨询', color: '#6366f1' },
  after_sales:     { label: '售后问题', color: '#f59e0b' },
  logistics:       { label: '物流查询', color: '#10b981' },
  complaint:       { label: '投诉建议', color: '#f43f5e' },
  chat:            { label: '闲聊', color: '#8b5cf6' },
  other:           { label: '其他', color: '#6b7280' },
}
function intentLabel(intent: string | undefined) {
  return intentMap[intent || ''] || { label: intent || '未知', color: '#9ca3af' }
}
</script>

<template>
  <div class="chat-layout">
    <!-- 遮罩 -->
    <div v-if="sidebarOpen" class="overlay" @click="sidebarOpen = false"></div>

    <!-- 侧边栏 -->
    <aside class="sidebar" :class="{ open: sidebarOpen }">
      <div class="sidebar-top">
        <button class="btn-new-chat" @click="newChat">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
          新对话
        </button>

        <nav class="sidebar-nav">
          <router-link to="/sessions" class="nav-item">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            历史会话
          </router-link>
          <router-link to="/kb" class="nav-item">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
            知识库
          </router-link>
          <router-link to="/admin" class="nav-item">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>
            管理后台
          </router-link>
        </nav>
      </div>

      <div class="sidebar-bottom">
        <div class="kb-selector">
          <label>知识库路由</label>
          <select v-model="selectedKbId">
            <option :value="null">自动选择</option>
            <option v-for="kb in knowledgeBases" :key="kb.id" :value="kb.id">{{ kb.name }}</option>
          </select>
        </div>
        <div v-if="remainingQuota !== null" class="quota-badge">
          今日剩余 <strong>{{ remainingQuota }}</strong> 次
        </div>
        <div class="user-row">
          <div class="user-avatar">{{ auth.user?.nickname?.[0] || 'U' }}</div>
          <span class="user-name">{{ auth.user?.nickname }}</span>
          <button class="btn-logout" @click="auth.logout(); router.push('/login')" title="退出登录">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
          </button>
        </div>
      </div>
    </aside>

    <!-- 主聊天区 -->
    <main class="main">
      <!-- 移动端菜单按钮 -->
      <button class="menu-btn" @click="sidebarOpen = !sidebarOpen">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
      </button>

      <!-- 消息列表 -->
      <div ref="chatContainer" class="chat-area">
        <!-- 空状态 -->
        <div v-if="messages.length === 0 && !streamingContent" class="welcome">
          <div class="welcome-icon">
            <svg width="56" height="56" viewBox="0 0 56 56" fill="none">
              <rect width="56" height="56" rx="16" fill="url(#wgrad)"/>
              <path d="M18 28c0 5.5 4.5 10 10 10s10-4.5 10-10-4.5-10-10-10" stroke="#fff" stroke-width="3" stroke-linecap="round" fill="none"/>
              <circle cx="28" cy="28" r="4" fill="#fff"/>
              <defs>
                <linearGradient id="wgrad" x1="0" y1="0" x2="56" y2="56">
                  <stop stop-color="#6366f1"/><stop offset="1" stop-color="#8b5cf6"/>
                </linearGradient>
              </defs>
            </svg>
          </div>
          <h2>您好，{{ auth.user?.nickname || '用户' }}</h2>
          <p>我是您的 AI 智能客服，有什么可以帮助您的？</p>
          <div class="quick-cards">
            <button @click="sendFollowUp('你们店铺有什么优惠活动？')">
              <span class="qc-icon">🎁</span> 优惠活动
            </button>
            <button @click="sendFollowUp('发货和物流大概多久？')">
              <span class="qc-icon">🚚</span> 发货物流
            </button>
            <button @click="sendFollowUp('如何申请退款退货？')">
              <span class="qc-icon">🔄</span> 退款退货
            </button>
            <button @click="sendFollowUp('转人工客服')">
              <span class="qc-icon">💁</span> 人工客服
            </button>
          </div>
        </div>

        <!-- 消息列表 -->
        <div
          v-for="(msg, i) in messages"
          :key="i"
          :class="['msg-row', msg.role]"
        >
          <!-- AI 头像 -->
          <div v-if="msg.role === 'assistant'" class="msg-avatar ai-avatar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#6366f1" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>
          </div>

          <div class="msg-body">
            <div class="msg-bubble">
              <!-- 用户消息 -->
              <template v-if="msg.role === 'user'">
                {{ msg.content }}
                <div v-if="msg.intent" class="intent-tag" :style="{ borderColor: intentLabel(msg.intent).color, color: intentLabel(msg.intent).color }">
                  {{ intentLabel(msg.intent).label }}
                </div>
              </template>
              <!-- AI 消息 — Markdown 渲染 -->
              <div v-else-if="msg.role === 'assistant'" class="markdown-body" v-html="renderMarkdown(msg.content)"></div>
              <!-- 系统消息 -->
              <template v-else>{{ msg.content }}</template>
            </div>

            <!-- 知识来源 -->
            <div v-if="msg.sources?.length" class="msg-sources">
              <span class="sources-label">参考来源</span>
              <span
                v-for="s in msg.sources"
                :key="s.doc_name"
                class="source-chip"
                :title="s.snippet"
              >{{ s.doc_name }}</span>
            </div>

            <!-- 反馈 + 追问 -->
            <div v-if="msg.role === 'assistant' && msg.messageId" class="msg-actions">
              <div class="feedback-btns">
                <button
                  :class="['fb-btn', { active: msg.feedback === 'like' }]"
                  @click="toggleFeedback(msg, 'like')"
                  title="有帮助"
                >
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/></svg>
                </button>
                <button
                  :class="['fb-btn', { active: msg.feedback === 'dislike' }]"
                  @click="toggleFeedback(msg, 'dislike')"
                  title="没帮助"
                >
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h2.67A2.31 2.31 0 0 1 22 4v7a2.31 2.31 0 0 1-2.33 2H17"/></svg>
                </button>
              </div>

              <!-- 文字反馈输入 -->
              <div v-if="showFeedbackInput === msg.messageId" class="feedback-text-row">
                <input
                  v-model="feedbackTextMap[msg.messageId]"
                  type="text"
                  placeholder="补充一些反馈意见..."
                  maxlength="500"
                  @keyup.enter="submitFeedbackText(msg)"
                  @keyup.escape="cancelFeedbackInput(msg)"
                  class="feedback-text-input"
                  ref="fbInput"
                />
                <button class="fb-submit" @click="submitFeedbackText(msg)">发送</button>
                <button class="fb-cancel" @click="cancelFeedbackInput(msg)">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                </button>
              </div>

              <!-- 已提交的文字反馈 -->
              <div v-if="msg.feedback_text && showFeedbackInput !== msg.messageId" class="feedback-text-done">
                💬 "{{ msg.feedback_text }}"
              </div>

              <!-- 追问建议 -->
              <div v-if="msg.followUp?.length && i === messages.length - 1" class="followup-row">
                <button
                  v-for="q in msg.followUp"
                  :key="q"
                  class="followup-chip"
                  @click="sendFollowUp(q)"
                >{{ q }}</button>
              </div>
            </div>
          </div>

          <!-- 用户头像 -->
          <div v-if="msg.role === 'user'" class="msg-avatar user-avatar-msg">
            {{ auth.user?.nickname?.[0] || 'U' }}
          </div>
        </div>

        <!-- 流式输出 -->
        <div v-if="isStreaming" class="msg-row assistant">
          <div class="msg-avatar ai-avatar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#6366f1" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/></svg>
          </div>
          <div class="msg-body">
            <div class="msg-bubble">
              <div class="markdown-body" v-html="renderMarkdown(streamingContent)"></div>
              <span class="typing-cursor"></span>
            </div>
          </div>
        </div>
      </div>

      <!-- 底部输入区 -->
      <footer class="composer">
        <div class="composer-inner">
          <textarea
            v-model="inputText"
            placeholder="输入您的问题，Enter 发送（最多 500 字）..."
            :disabled="isStreaming"
            @keydown.enter.exact.prevent="send"
            rows="1"
            maxlength="500"
          ></textarea>
          <button
            v-if="!isStreaming"
            :disabled="!inputText.trim()"
            class="send-btn"
            @click="send"
            title="发送"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>
          </button>
          <button v-else class="stop-btn" @click="abort" title="停止生成">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="16" height="16" rx="2"/></svg>
          </button>
        </div>
        <div class="composer-hint">
          <span>{{ inputText.length }}/500</span>
        </div>
      </footer>
    </main>
  </div>
</template>

<style scoped>
/* ===== Layout ===== */
.chat-layout {
  display: flex; height: 100vh; overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  color: #1e1e2e;
}

/* ===== Sidebar ===== */
.sidebar {
  width: 280px; min-width: 280px;
  background: #1a1b23; color: #e1e1e8;
  display: flex; flex-direction: column;
  padding: 16px; overflow-y: auto; z-index: 20;
}
.sidebar-top { flex: 1; }

.btn-new-chat {
  display: flex; align-items: center; gap: 10px;
  width: 100%; padding: 11px 14px;
  background: #2a2b35; color: #e1e1e8;
  border: 1px solid #3a3b44; border-radius: 10px;
  font-size: 14px; font-weight: 500; cursor: pointer;
  transition: all .15s; margin-bottom: 12px; font-family: inherit;
}
.btn-new-chat:hover { background: #32333e; border-color: #4a4b55; }

.sidebar-nav { display: flex; flex-direction: column; gap: 2px; }
.nav-item {
  display: flex; align-items: center; gap: 12px;
  padding: 10px 14px; border-radius: 8px;
  font-size: 13px; color: #a1a1b0; text-decoration: none;
  transition: all .15s;
}
.nav-item:hover, .nav-item.router-link-active { background: #2a2b35; color: #e1e1e8; }

.sidebar-bottom {
  border-top: 1px solid #2a2b35; padding-top: 14px;
  display: flex; flex-direction: column; gap: 10px;
}
.kb-selector label { font-size: 11px; color: #6b6b80; display: block; margin-bottom: 4px; text-transform: uppercase; letter-spacing: .05em; }
.kb-selector select {
  width: 100%; padding: 8px 10px; border-radius: 8px;
  border: 1px solid #3a3b44; background: #2a2b35; color: #e1e1e8;
  font-size: 13px; outline: none; font-family: inherit;
}

.quota-badge {
  background: #2a2b35; border-radius: 8px; padding: 8px 12px;
  font-size: 12px; color: #a1a1b0; text-align: center;
}
.quota-badge strong { color: #e1e1e8; }

.user-row {
  display: flex; align-items: center; gap: 10px; padding: 4px 0;
}
.user-avatar {
  width: 32px; height: 32px; border-radius: 50%;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: #fff; display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 600; flex-shrink: 0;
}
.user-name { flex: 1; font-size: 13px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.btn-logout {
  background: none; border: none; color: #6b6b80; cursor: pointer;
  padding: 4px; border-radius: 6px; transition: all .15s;
}
.btn-logout:hover { color: #e1e1e8; background: #2a2b35; }

/* ===== Main Chat ===== */
.main {
  flex: 1; display: flex; flex-direction: column;
  background: #f8f9fc; min-width: 0; position: relative;
}

/* Menu button (mobile) */
.menu-btn {
  display: none; position: absolute; top: 12px; left: 12px; z-index: 10;
  background: #fff; border: 1px solid #e5e7eb; border-radius: 10px;
  padding: 8px; cursor: pointer; box-shadow: 0 1px 3px rgba(0,0,0,.06);
}

/* ===== Chat Area ===== */
.chat-area {
  flex: 1; overflow-y: auto; padding: 24px 0;
  display: flex; flex-direction: column;
}
.chat-area::-webkit-scrollbar { width: 6px; }
.chat-area::-webkit-scrollbar-thumb { background: #d1d5db; border-radius: 3px; }

/* ===== Welcome ===== */
.welcome {
  flex: 1; display: flex; flex-direction: column;
  align-items: center; justify-content: center; padding: 40px 20px;
}
.welcome-icon { margin-bottom: 20px; }
.welcome h2 { font-size: 24px; font-weight: 700; color: #1e1e2e; margin-bottom: 6px; }
.welcome p { color: #9ca3af; font-size: 15px; margin-bottom: 32px; }

.quick-cards {
  display: grid; grid-template-columns: repeat(2, 1fr);
  gap: 10px; max-width: 440px; width: 100%;
}
.quick-cards button {
  display: flex; align-items: center; gap: 8px;
  padding: 14px 18px; background: #fff;
  border: 1px solid #e5e7eb; border-radius: 14px;
  font-size: 14px; cursor: pointer; transition: all .2s;
  color: #374151; text-align: left; font-family: inherit;
  box-shadow: 0 1px 2px rgba(0,0,0,.03);
}
.quick-cards button:hover {
  border-color: #6366f1; color: #6366f1;
  box-shadow: 0 4px 16px rgba(99,102,241,.1);
  transform: translateY(-1px);
}
.qc-icon { font-size: 18px; }

/* ===== Messages ===== */
.msg-row {
  display: flex; gap: 12px;
  padding: 16px 24px; max-width: 860px;
  width: 100%; margin: 0 auto;
}
.msg-row.user { justify-content: flex-end; }
.msg-row.system { justify-content: center; color: #9ca3af; font-size: 13px; }

.msg-avatar {
  width: 34px; height: 34px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; margin-top: 4px;
}
.ai-avatar { background: #eef2ff; }
.user-avatar-msg {
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: #fff; font-size: 13px; font-weight: 600;
}

.msg-body { max-width: 78%; min-width: 0; }

.msg-bubble {
  padding: 14px 18px; border-radius: 16px;
  font-size: 14px; line-height: 1.7; word-break: break-word;
}
.msg-row.user .msg-bubble {
  background: #6366f1; color: #fff;
  border-bottom-right-radius: 6px;
}
.intent-tag {
  display: inline-block; margin-top: 6px;
  padding: 2px 10px; border: 1px solid; border-radius: 20px;
  font-size: 11px; opacity: .9; letter-spacing: .02em;
  background: rgba(255,255,255,.12);
}
.msg-row.assistant .msg-bubble {
  background: #fff; color: #1e1e2e;
  border-bottom-left-radius: 6px;
  box-shadow: 0 1px 3px rgba(0,0,0,.05), 0 0 0 1px rgba(0,0,0,.03);
}
.msg-row.system .msg-bubble {
  background: none; color: #9ca3af; font-size: 13px; padding: 4px 0;
}

/* Markdown */
.markdown-body :deep(p) { margin: 0 0 8px; }
.markdown-body :deep(p:last-child) { margin-bottom: 0; }
.markdown-body :deep(code) {
  background: rgba(0,0,0,.06); padding: 2px 6px; border-radius: 4px; font-size: .9em;
}
.markdown-body :deep(pre) {
  background: #1e1e2e; color: #e1e1e8; padding: 14px; border-radius: 10px;
  overflow-x: auto; margin: 8px 0; font-size: 13px;
}
.markdown-body :deep(ul), .markdown-body :deep(ol) { padding-left: 20px; margin: 6px 0; }
.markdown-body :deep(li) { margin-bottom: 4px; }

.msg-row.user .markdown-body :deep(code) {
  background: rgba(255,255,255,.15); color: #fff;
}

/* Typing cursor */
.typing-cursor {
  display: inline-block; width: 3px; height: 18px;
  background: #6366f1; border-radius: 1px;
  vertical-align: text-bottom; margin-left: 1px;
  animation: cursor-blink 1s step-end infinite;
}
@keyframes cursor-blink { 0%, 100% { opacity: 1; } 50% { opacity: 0; } }

/* ===== Sources ===== */
.msg-sources { margin-top: 8px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.sources-label {
  font-size: 11px; color: #9ca3af; font-weight: 500;
  text-transform: uppercase; letter-spacing: .04em;
}
.source-chip {
  display: inline-block; padding: 3px 10px;
  background: #f3f4f6; border: 1px solid #e5e7eb;
  border-radius: 20px; font-size: 11px; color: #6b7280;
  cursor: default; max-width: 160px; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap;
}

/* ===== Actions ===== */
.msg-actions { margin-top: 10px; }
.feedback-btns { display: flex; gap: 4px; margin-bottom: 8px; }
.fb-btn {
  background: none; border: 1px solid transparent; border-radius: 8px;
  padding: 5px; cursor: pointer; color: #9ca3af;
  transition: all .15s; display: flex;
}
.fb-btn:hover { background: #f3f4f6; color: #6b7280; }
.fb-btn.active { color: #6366f1; background: #eef2ff; border-color: #e0e7ff; }

.feedback-text-row {
  display: flex; gap: 6px; align-items: center; margin-top: 6px;
}
.feedback-text-input {
  flex: 1; padding: 6px 12px; border: 1.5px solid #e5e7eb; border-radius: 10px;
  font-size: 12px; outline: none; font-family: inherit; background: #f9fafb;
  transition: all .15s;
}
.feedback-text-input:focus { border-color: #6366f1; background: #fff; }
.fb-submit {
  background: #6366f1; color: #fff; border: none;
  padding: 6px 12px; border-radius: 8px; font-size: 11px; cursor: pointer;
  font-family: inherit; white-space: nowrap;
}
.fb-submit:hover { background: #4f46e5; }
.fb-cancel {
  background: none; border: none; color: #9ca3af; cursor: pointer;
  padding: 4px; border-radius: 6px; display: flex;
}
.fb-cancel:hover { color: #6b7280; background: #f3f4f6; }

.feedback-text-done {
  font-size: 12px; color: #6366f1; font-style: italic;
  margin-top: 4px; max-width: 100%; overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap;
}

.followup-row { display: flex; flex-wrap: wrap; gap: 6px; }
.followup-chip {
  padding: 6px 14px; background: #fff; border: 1px solid #e5e7eb;
  border-radius: 20px; font-size: 12px; color: #6366f1; cursor: pointer;
  transition: all .15s; font-family: inherit;
}
.followup-chip:hover {
  background: #eef2ff; border-color: #c7d2fe; color: #4f46e5;
}

/* ===== Composer ===== */
.composer {
  padding: 12px 24px 20px; background: transparent;
  max-width: 860px; width: 100%; margin: 0 auto;
}
.composer-inner {
  display: flex; gap: 8px; align-items: flex-end;
  background: #fff; border-radius: 16px;
  padding: 6px 6px 6px 18px;
  border: 1.5px solid #e5e7eb;
  transition: all .2s;
  box-shadow: 0 1px 3px rgba(0,0,0,.04);
}
.composer-inner:focus-within {
  border-color: #6366f1;
  box-shadow: 0 0 0 4px rgba(99,102,241,.08), 0 4px 16px rgba(0,0,0,.06);
}
.composer-inner textarea {
  flex: 1; padding: 8px 0; border: none; outline: none;
  font-size: 14px; resize: none; max-height: 150px;
  background: transparent; color: #1e1e2e; font-family: inherit;
  line-height: 1.5;
}
.composer-inner textarea::placeholder { color: #b0b7c3; }

.send-btn, .stop-btn {
  width: 38px; height: 38px; border-radius: 12px;
  border: none; cursor: pointer; display: flex;
  align-items: center; justify-content: center;
  transition: all .15s; flex-shrink: 0;
}
.send-btn {
  background: #6366f1; color: #fff;
}
.send-btn:hover:not(:disabled) { background: #4f46e5; transform: scale(1.05); }
.send-btn:disabled { opacity: .35; cursor: not-allowed; }
.stop-btn { background: #ef4444; color: #fff; }
.stop-btn:hover { background: #dc2626; }

.composer-hint { text-align: right; margin-top: 4px; }
.composer-hint span { font-size: 11px; color: #d1d5db; }

/* ===== Overlay (mobile) ===== */
.overlay {
  display: none; position: fixed; inset: 0;
  background: rgba(0,0,0,.4); z-index: 15;
}

/* ===== Responsive ===== */
@media (max-width: 768px) {
  .sidebar {
    position: fixed; top: 0; left: 0; bottom: 0;
    transform: translateX(-100%); transition: transform .25s ease;
  }
  .sidebar.open { transform: translateX(0); }
  .overlay { display: block; }
  .menu-btn { display: flex; }
  .msg-row { padding: 12px 16px; }
  .msg-body { max-width: 85%; }
  .composer { padding: 8px 12px 16px; }
  .quick-cards { grid-template-columns: 1fr; max-width: 300px; }
}
</style>
